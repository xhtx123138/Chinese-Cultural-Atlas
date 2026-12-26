# -*- coding: utf-8 -*-
"""导出数据包 + 调用网站导入接口。

包结构（zip）：
  manifest.json     版本、数量、sha256、生成时间
  data.json         节点/边/证据/图片（网站 import 用）
  review.json       每条候选的复核记录
  media/...         下载到本地的图片
  README.txt        导入说明

网站接口约定：
  POST /api/import/package
  Content-Type: application/zip
  X-Import-Token: <口令>
  返回 {code:0,data:{inserted:{...},updated:{...},errors:[]}}
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Iterable

import db
import clean
import paths

EXPORT_DIR = paths.EXPORT_DIR
APP_VERSION = "2.0.0"


def _candidate_evidence(c: dict) -> dict:
    return {
        "quote": c.get("quote") or "",
        "source_title": c.get("source_title") or "",
        "source_url": c.get("source_url") or "",
        "locator": c.get("locator") or "",
        "quote_type": c.get("quote_type") or "原文",
    }


def build_package(job_id: str = "", topic: str = "") -> Path:
    cands = db.list_candidates(limit=2000)
    cands = [c for c in cands if c.get("status") in ("approved", "auto_pass")]
    if job_id:
        cands = [c for c in cands if c.get("job_id") == job_id]
    if topic:
        cands = [c for c in cands if c.get("topic") == topic]
    if not cands:
        raise RuntimeError("没有可导出的候选：请先复核/通过至少一条")

    topic_name = topic or (cands[0].get("topic") or "未命名主题")
    nodes: list[dict] = []
    edges: list[dict] = []
    media_items: list[dict] = []
    name_to_id: dict[str, str] = {}
    page_title_to_id: dict[str, str] = {}
    skipped = 0

    def add_node(name: str, typ: str, *, subtype: str = "", dynasty: str = "",
                 source_url: str = "", source_title: str = "", status: str = "待核对",
                 confidence: float = 0.0, note: str = "",
                 lon: float | None = None, lat: float | None = None) -> str:
        original = (name or "").strip() or "未命名"
        name = clean.to_simplified(original)
        if name in name_to_id:
            name_to_id[original] = name_to_id[name]
            return name_to_id[name]
        nid = f"n{9000 + len(nodes) + 1:04d}"
        node = {
            "id": nid, "topic": topic_name, "name": name, "type": typ or "文献",
            "subtype": subtype or typ or "文献", "dynasty": dynasty or "",
            "source_url": source_url or "", "source_title": source_title or "",
            "status": status, "confidence": round(float(confidence or 0), 3),
            "note": note or "",
        }
        if lon is not None and lat is not None:
            node["lon"], node["lat"] = float(lon), float(lat)
        nodes.append(node)
        name_to_id[name] = nid
        name_to_id[original] = nid
        return nid

    def topic_anchor(topic: str) -> str | None:
        """给“单页证据”一个落点：主题锚点。只在引文真的提到主题时使用。"""
        topic = (topic or "").strip()
        if not topic or topic in ("未命名主题",):
            return None
        if topic not in name_to_id:
            typ = "地点" if re.search(r"(山|寺|楼|亭|陵|州|县|市|镇|书院|江|河|湖)", topic) else "事件"
            add_node(topic, typ, source_title="主题锚点（采集程序补建）",
                     status="待核对", note="采集程序补建的主题锚点，待人工核对")
        return name_to_id.get(topic)

    # 先建 node 候选
    for c in cands:
        if c.get("kind") == "node":
            nid = add_node(c.get("name") or c.get("source_title") or "未命名",
                           c.get("type") or "文献", subtype=c.get("subtype") or "",
                           dynasty=c.get("dynasty") or "",
                           source_url=c.get("source_url") or "",
                           source_title=c.get("source_title") or "",
                           status=c.get("data_status") or "待核对",
                           confidence=c.get("confidence") or 0,
                           note=c.get("review_note") or "",
                           lon=c.get("place_lon"), lat=c.get("place_lat"))
            page_title_to_id[c.get("source_title") or c.get("name") or ""] = nid

    # 每条 evidence 找一条边；没有就建“文献→主体”的记载边
    evidence_by_edge: dict[str, list[dict]] = {}
    edge_seen: dict[tuple, dict] = {}
    for c in cands:
        if c.get("kind") != "edge":
            continue
        subj = (c.get("subject") or "").strip()
        obj = (c.get("object") or "").strip()
        rel = (c.get("relation") or "记载").strip()
        if not subj or not obj:
            continue
        if subj == obj:
            skipped += 1
            continue
        if subj not in name_to_id:
            add_node(subj, "人物", source_url=c.get("source_url") or "",
                     source_title=c.get("source_title") or "", status="待核对",
                     confidence=c.get("confidence") or 0, note="由关系候选补建，待核对")
        if obj not in name_to_id:
            add_node(obj, "文献", source_url=c.get("source_url") or "",
                     source_title=c.get("source_title") or "", status="待核对",
                     confidence=c.get("confidence") or 0, note="由关系候选补建，待核对")
        key = (name_to_id[subj], name_to_id[obj], rel)
        if key in edge_seen:
            continue
        eid = f"e{9000 + len(edges) + 1:04d}"
        edge = {
            "id": eid, "topic": topic_name, "source": key[0], "target": key[1],
            "relation": rel, "evidence": (c.get("quote") or "")[:200],
            "source_url": c.get("source_url") or "", "status": c.get("data_status") or "待核对",
            "confidence": round(float(c.get("confidence") or 0), 3),
            "origin": "auto_fetch", "evidence_list": [],
        }
        edge_seen[key] = edge
        edges.append(edge)
        evidence_by_edge[eid] = []

    for c in cands:
        if c.get("kind") != "evidence":
            continue
        subj = (c.get("subject") or c.get("name") or "").strip()
        if not subj:
            continue
        # 找已有边：subject 是 source 或 target
        target_edge = None
        for e in edges:
            s_name = next((n["name"] for n in nodes if n["id"] == e["source"]), "")
            t_name = next((n["name"] for n in nodes if n["id"] == e["target"]), "")
            if subj in (s_name, t_name):
                target_edge = e
                break
        if target_edge is None:
            if subj not in name_to_id:
                add_node(subj, c.get("type") or "文献", source_url=c.get("source_url") or "",
                         source_title=c.get("source_title") or "", status="待核对",
                         confidence=c.get("confidence") or 0, note="由证据候选补建，待核对")
            doc_name = c.get("source_title") or "来源文献"
            if doc_name not in name_to_id:
                add_node(doc_name, "文献", source_url=c.get("source_url") or "",
                         source_title=doc_name, status="待核对",
                         confidence=c.get("confidence") or 0, note="爬取页面对应的来源文献")
            # 不能造自环：来源文献就是主体时，改用“主体—记载→主题锚点”
            if doc_name != subj:
                src_id, tgt_id, rel = name_to_id[doc_name], name_to_id[subj], "记载"
            else:
                anchor = topic_anchor(topic_name)
                q = clean.to_simplified(c.get("quote") or "")
                t = clean.to_simplified(topic_name)
                if not anchor or anchor == name_to_id[subj] or t not in q:
                    skipped += 1
                    continue
                src_id, tgt_id, rel = name_to_id[subj], anchor, "记载"
            if src_id == tgt_id:
                skipped += 1
                continue
            eid = f"e{9000 + len(edges) + 1:04d}"
            target_edge = {
                "id": eid, "topic": topic_name, "source": src_id,
                "target": tgt_id, "relation": rel,
                "evidence": (c.get("quote") or "")[:200],
                "source_url": c.get("source_url") or "",
                "status": c.get("data_status") or "待核对",
                "confidence": round(float(c.get("confidence") or 0), 3),
                "origin": "auto_fetch", "evidence_list": [],
            }
            edges.append(target_edge)
            evidence_by_edge[eid] = []
        target_edge["evidence_list"].append(_candidate_evidence(c))
        if not target_edge.get("evidence"):
            target_edge["evidence"] = (c.get("quote") or "")[:200]

    # 图片：按 page 对应的标题挂到节点
    for m in db.list_media():
        if job_id and m.get("job_id") != job_id:
            continue
        if m.get("status") != "downloaded" or not m.get("local_path"):
            continue
        page = db.get_page(int(m.get("page_id") or 0))
        title = (page or {}).get("title") or ""
        nid = page_title_to_id.get(title) or next(iter(name_to_id.values()), "")
        media_items.append({
            "node_id": nid, "url": m.get("url"), "page_url": m.get("page_url"),
            "local_path": m.get("local_path"), "mime": m.get("mime"),
            "bytes": m.get("bytes"), "license": m.get("license") or "待确认",
            "credit": m.get("credit") or "", "hash": m.get("hash") or "",
            "file_name": Path(m.get("local_path")).name,
        })

    topic_geo = next((c for c in cands if c.get("place_lon") is not None and c.get("place_lat") is not None), None)
    data = {
        "format": "culture-graph-package",
        "version": "2.0",
        "generated_at": db.now(),
        "generator": f"culture-crawler/{APP_VERSION}",
        "topics": [{"name": topic_name, "aliases": [], "summary": "采集程序导出",
                    "lon": topic_geo.get("place_lon") if topic_geo else None,
                    "lat": topic_geo.get("place_lat") if topic_geo else None,
                    "modern": topic_geo.get("place_name") if topic_geo else ""}],
        "nodes": nodes,
        "edges": edges,
        "media": media_items,
    }
    manifest = {
        "format": "culture-graph-package",
        "version": "2.0",
        "generator": f"culture-crawler/{APP_VERSION}",
        "generated_at": db.now(),
        "topic": topic_name,
        "counts": {"nodes": len(nodes), "edges": len(edges),
                   "evidence": sum(len(e.get("evidence_list") or []) for e in edges),
                   "media": len(media_items), "skipped": skipped},
        "data_sha256": hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
    }
    review = {"exported_at": db.now(), "candidates": [
        {"id": c["id"], "kind": c["kind"], "name": c["name"], "status": c["status"],
         "data_status": c["data_status"], "confidence": c["confidence"],
         "reviewer": c["reviewer"], "review_note": c["review_note"],
         "source_url": c["source_url"], "quote": c["quote"]}
        for c in cands
    ]}

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = EXPORT_DIR / f"package-{stamp}.zip"
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (root / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        (root / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")
        (root / "README.txt").write_text(
            "文化主题关联地图 · 采集数据包 v2\n"
            "1. 网站后端：POST /api/import/package（Content-Type: application/zip，X-Import-Token）。\n"
            "2. 也可以把 data.json 用旧接口 POST /api/import 导入（需要 X-Import-Token）。\n"
            "3. 图片在 media/，导入后应复制到后端 media/ 目录；media.json 的 file_name 对应包内文件。\n"
            "4. 所有节点默认“待核对”；只有人工复核通过并签字的才会是“已核对”。\n",
            encoding="utf-8")
        media_dir = root / "media"
        media_dir.mkdir(exist_ok=True)
        for m in media_items:
            src = Path(m.get("local_path") or "")
            if src.exists():
                shutil.copy2(src, media_dir / m["file_name"])
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in root.rglob("*"):
                if p.is_file():
                    z.write(p, p.relative_to(root).as_posix())
    db.add_export(str(out), manifest["counts"])
    return out


def import_package(zip_path: Path | str, base_url: str, token: str) -> dict:
    """把 zip 直接 POST 给网站。base_url 可以是 http://127.0.0.1:5000 或完整接口。"""
    p = Path(zip_path)
    if not p.exists():
        raise RuntimeError("找不到要导入的 zip")
    base = (base_url or "").strip().rstrip("/")
    if not base:
        raise RuntimeError("请填写网站地址，如 http://127.0.0.1:5000")
    endpoint = base if base.endswith("/api/import/package") else base + "/api/import/package"
    body = p.read_bytes()
    req = urllib.request.Request(endpoint, data=body, method="POST", headers={
        "Content-Type": "application/zip",
        "X-Import-Token": token or "",
        "X-Package-Name": p.name,
        "User-Agent": "culture-crawler/2.0",
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read(500000).decode("utf-8", "ignore")
        return json.loads(raw)
    except urllib.error.HTTPError as e:
        detail = e.read(2000).decode("utf-8", "ignore")
        raise RuntimeError(f"HTTP {e.code}: {detail[:300]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"连不上网站：{e.reason}") from e
