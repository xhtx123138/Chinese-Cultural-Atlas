# -*- coding: utf-8 -*-
"""课题8 v2 · 文脉山河后端（零第三方依赖，可部署到 2C2G 小服务器）

- 给文脉山河前端提供 /api/ui/*（含 bootstrap 全量数据）；
- 保留 legacy 常用接口；
- 接收采集台的 POST /api/import/package（zip），导入后重算 facets/地图挂靠；
- 直接托管 frontend/dist。

启动：
    python server.py
默认 http://127.0.0.1:5000

生产：Nginx 静态 + 反代 /api/，systemd 守护本进程；见 deploy/README.md。
"""
from __future__ import annotations

import io
import hmac
import json
import mimetypes
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import geo

# Windows 本地源码运行时控制台可能是 GBK；输出中文/符号不要直接崩掉。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATA = Path(os.environ.get("WENMAI_DATA", (BASE / ".." / "data").resolve()))
UI = DATA / "ui"
MEDIA = DATA / "media"
DIST = Path(os.environ.get("WENMAI_DIST", (BASE / ".." / "frontend" / "dist").resolve()))
CORRECTIONS = DATA / "corrections.json"
IMPORT_TOKEN = os.environ.get("IMPORT_TOKEN", "change-me-before-deploy")
REVIEW_TOKEN = os.environ.get("REVIEW_TOKEN", IMPORT_TOKEN)
CORS_ORIGIN = os.environ.get("CORS_ORIGIN", "").strip()
REVIEWS = DATA / "reviews.json"
APP_VERSION = "2.0"
MAX_UPLOAD = int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024
VALID_STATUS = {"已核对", "待核对", "存疑"}


def append_review(kind: str, object_id: str, status: str, reviewer: str, note: str) -> None:
    try:
        rows = json.loads(REVIEWS.read_text(encoding="utf-8")) if REVIEWS.exists() else []
    except Exception:
        rows = []
    rows.append({"kind": kind, "id": object_id, "status": status,
                 "reviewer": reviewer, "note": note, "at": now()})
    try:
        REVIEWS.write_text(json.dumps(rows[-500:], ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

TYPE_MAP = {"人物": "人物", "地点": "地点", "文献": "作品", "书法作品": "作品", "临本": "作品", "事件": "事件"}
RELS = {"创作", "临摹", "记载", "交游", "收藏", "题跋"}
STATUS = {"已核对", "待核对", "存疑"}
QT = {"原文", "著录", "图版", "推断"}

# 新主题没有坐标时，给课题常用主题一个可解释的落点；未知主题不硬造坐标。
TOPIC_COORDS = {
    "兰亭": (120.49, 30.00, "浙江绍兴"),
    "黄州": (114.87, 30.45, "湖北黄冈"),
    "庐山": (115.98, 29.55, "江西九江"),
    "会稽": (120.58, 30.00, "浙江绍兴"),
}

# 只覆盖课题常用字，用于采集包/旧数据的繁简去重。
T2S = str.maketrans({
    "蘭": "兰", "書": "书", "畫": "画", "臨": "临", "題": "题", "記": "记",
    "錄": "录", "閣": "阁", "樓": "楼", "東": "东", "晉": "晋", "興": "兴",
    "學": "学", "會": "会", "陰": "阴", "陽": "阳", "黃": "黄", "廬": "庐",
    "蘇": "苏", "軾": "轼", "趙": "赵", "顏": "颜", "歐": "欧", "詢": "询",
    "馮": "冯", "蕭": "萧", "辯": "辩", "慶": "庆", "曆": "历", "歷": "历",
    "寧": "宁", "觀": "观", "寶": "宝", "館": "馆", "國": "国", "圖": "图",
    "詩": "诗", "詞": "词", "賦": "赋", "傳": "传", "贊": "赞", "銘": "铭",
})


def simp(s: str) -> str:
    return (s or "").translate(T2S)

STORE: dict = {}
STORE_LOCK = threading.RLock()
AUTH_LOCK = threading.Lock()
RATE: dict[str, list] = {}


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def load() -> None:
    for name in ("entries", "places", "relations", "topics", "facets"):
        p = UI / f"{name}.json"
        STORE[name] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    if not CORRECTIONS.exists():
        CORRECTIONS.write_text("[]", encoding="utf-8")


def save() -> None:
    """原子写回 UI JSON，并同步到前端 src/data（开发时 Vite HMR 会自动刷新）。"""
    with STORE_LOCK:
        UI.mkdir(parents=True, exist_ok=True)
        fe = (BASE / ".." / "frontend" / "src" / "data").resolve()
        for name in ("entries", "places", "relations", "topics", "facets"):
            p = UI / f"{name}.json"
            tmp = p.with_suffix(".tmp")
            text = json.dumps(STORE[name], ensure_ascii=False, indent=2)
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(p)
            if fe.exists() and os.environ.get("WENMAI_SYNC_FE", "1") != "0":
                (fe / f"{name}.json").write_text(text, encoding="utf-8")


def rebuild_facets() -> None:
    """导入后重算筛选项；否则新主题/新类型不会出现在筛选条。"""
    def uniq(vals):
        seen, out = set(), []
        for v in vals:
            v = (v or "").strip()
            if v and v not in seen:
                seen.add(v)
                out.append(v)
        return out
    STORE["facets"] = {
        "types": uniq(e.get("type") for e in STORE["entries"]),
        "subtypes": uniq(e.get("subtype") for e in STORE["entries"]),
        "dynasties": uniq(e.get("dynasty") for e in STORE["entries"]),
        "genres": uniq(e.get("genre") for e in STORE["entries"]),
        "sources": uniq(s.get("label") for e in STORE["entries"] for s in e.get("sources", [])),
        "topics": uniq(t.get("name") for t in STORE["topics"]),
    }


def find_anchor(topic: str) -> dict | None:
    """给导入节点找地图落点：优先同名/同主题地点，其次主题坐标。"""
    topic = (topic or "").strip()
    if not topic:
        return None
    for p in STORE["places"]:
        if p.get("name") == topic or p.get("topic") == topic:
            return p
    t = next((x for x in STORE["topics"] if x.get("name") == topic), None)
    if t and t.get("lon") is not None and t.get("lat") is not None:
        p = {"id": "topic-" + str(len(STORE["places"]) + 1), "name": topic,
             "modern": t.get("modern", ""), "lon": float(t["lon"]), "lat": float(t["lat"]),
             "dynasty": "", "count": 0, "topic_count": 0, "figures": [],
             "topic": topic, "summary": t.get("summary", "")}
        STORE["places"].append(p)
        return p
    coords = TOPIC_COORDS.get(topic)
    if coords:
        p = {"id": "topic-" + str(len(STORE["places"]) + 1), "name": topic,
             "modern": coords[2], "lon": coords[0], "lat": coords[1],
             "dynasty": "", "count": 0, "topic_count": 0, "figures": [],
             "topic": topic, "summary": (t or {}).get("summary", "采集导入主题点")}
        STORE["places"].append(p)
        return p
    # 未知主题：本地地名库/可选 Nominatim；仍查不到就不硬造坐标。
    g = geo.lookup(topic)
    if g and g.get("lon") is not None and g.get("lat") is not None:
        p = {"id": "topic-" + str(len(STORE["places"]) + 1), "name": topic,
             "modern": g.get("modern", ""), "lon": float(g["lon"]), "lat": float(g["lat"]),
             "dynasty": "", "count": 0, "topic_count": 0, "figures": [],
             "topic": topic,
             "summary": f"地名库匹配（{g.get('source', 'geo')}），待核对"}
        STORE["places"].append(p)
        return p
    return None


def norm(s: str) -> str:
    return re.sub(r"[\s\u3000，。；：、！？,.;:!?…—\-–·「」『』〈〉《》〔〕（）()\[\]\"'“”‘’]", "", (s or "").lower())


def genre_of(name: str) -> str:
    for g in ("序", "诗", "词", "赋", "记", "帖", "碑", "志", "传", "考", "录", "表", "铭", "赞", "论", "说", "图", "跋"):
        if (name or "").endswith(g):
            return g
    return ""


def next_node_id() -> str:
    mx = 0
    for e in STORE["entries"]:
        m = re.fullmatch(r"n(\d{4})", e.get("id", ""))
        if m:
            mx = max(mx, int(m.group(1)))
    return f"n{mx + 1:04d}"


def next_edge_id() -> str:
    mx = 0
    for r in STORE["relations"]:
        m = re.fullmatch(r"e(\d{4})", r.get("id", ""))
        if m:
            mx = max(mx, int(m.group(1)))
    return f"e{mx + 1:04d}"


def topic_counts() -> dict:
    out: dict[str, dict] = {}
    for e in STORE["entries"]:
        t = out.setdefault(e.get("topic", ""), {"nodes": 0, "edges": 0})
        t["nodes"] += 1
    for r in STORE["relations"]:
        t = out.setdefault(r.get("topic", ""), {"nodes": 0, "edges": 0})
        t["edges"] += 1
    return out


# ---------------- search ----------------
def do_search(q: str, fuzzy: bool, relation: bool, block: list[str], focus: str) -> dict:
    t0 = time.time()
    entries = STORE["entries"]
    nq = norm(q)
    out = []
    for e in entries:
        if nq:
            fields = [e.get("name", ""), e.get("dynasty", ""), e.get("genre", ""), e.get("subtype", "")] + e.get("aliases", []) + e.get("tags", [])
            if fuzzy:
                fields += [e.get("summary", ""), e.get("topic", "")] + [w.get("title", "") for w in e.get("works", [])]
            if not any(nq in norm(f) for f in fields if f):
                continue
        if focus:
            if focus == "体裁":
                if not e.get("genre"):
                    continue
            elif e.get("type") != focus:
                continue
        if block and e.get("dynasty") in block:
            continue
        out.append(e)

    related_from: dict[str, str] = {}
    if relation and nq:
        seed = {e["id"] for e in out}
        extra = {}
        for e in out:
            for r in e.get("relations", []):
                rel = next((x for x in STORE["relations"] if x.get("id") == r.get("id")), None)
                if not rel:
                    continue
                oid = rel["source"] if rel["source"] != e["id"] else rel["target"]
                if oid in seed or oid in extra:
                    continue
                other = next((x for x in entries if x.get("id") == oid), None)
                if not other:
                    continue
                if block and other.get("dynasty") in block:
                    continue
                if focus and focus != "体裁" and other.get("type") != focus:
                    continue
                extra[oid] = other
                related_from[oid] = e.get("name", "")
        out += list(extra.values())

    out.sort(key=lambda e: (-len(e.get("relations", [])), -float(e.get("confidence") or 0), e.get("name", "")))

    seen = set()
    places = []
    for e in out:
        for p in e.get("places", []):
            if p.get("name") in seen:
                continue
            seen.add(p.get("name"))
            hit = next((x for x in STORE["places"] if x.get("name") == p.get("name")), None)
            if hit:
                places.append(hit)
    if not nq and not focus and not block:
        places = STORE["places"]

    return {
        "total": len(out),
        "items": out,
        "places": places,
        "tookMs": max(1, int((time.time() - t0) * 1000)),
        "relatedFrom": related_from,
    }


# ---------------- import package ----------------
def remap_package(data: dict, zf: zipfile.ZipFile | None = None) -> dict:
    topics = data.get("topics") or []
    nodes = data.get("nodes") or []
    edges = data.get("edges") or []
    media = data.get("media") or [] if zf is not None else []
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("data.json 缺 nodes/edges")

    topic_name = (topics[0].get("name") if topics else "") or "未命名主题"
    topic_meta = topics[0] if topics else {}
    topic_lon = topic_meta.get("lon")
    topic_lat = topic_meta.get("lat")
    topic_modern = topic_meta.get("modern") or ""
    topic_summary = topic_meta.get("summary") or "采集导入"
    exist_topic = next((t for t in STORE["topics"] if t.get("name") == topic_name), None)
    if not exist_topic:
        STORE["topics"].append({
            "name": topic_name, "aliases": [], "summary": topic_summary,
            "node_count": 0, "edge_count": 0, "lon": topic_lon, "lat": topic_lat,
            "modern": topic_modern,
        })
    elif exist_topic.get("lon") is None and topic_lon is not None:
        exist_topic.update({"lon": topic_lon, "lat": topic_lat, "modern": topic_modern})

    remap: dict[str, str] = {}
    inserted_nodes = 0
    for n in nodes:
        old = n.get("id") or ""
        if not re.fullmatch(r"n\d{4,5}", old):
            raise ValueError(f"节点 id 非法：{old}")
        # 已有同主题同名则复用（不因“文献/书法作品”子类型不同而造重复）
        exist = next((e for e in STORE["entries"]
                      if e.get("topic") == n.get("topic", topic_name)
                      and simp(e.get("name")) == simp(n.get("name"))), None)
        if exist:
            remap[old] = exist["id"]
            continue
        nid = next_node_id()
        remap[old] = nid
        e = {
            "id": nid, "name": simp(n.get("name", "")),
            "type": TYPE_MAP.get(n.get("type", ""), "作品"),
            "subtype": n.get("type", ""), "topic": n.get("topic", topic_name),
            "dynasty": n.get("dynasty", ""), "years": "",
            "aliases": [], "summary": n.get("note", "") or "",
            "tags": [x for x in [n.get("type", ""), n.get("dynasty", ""), n.get("topic", "")] if x],
            "genre": genre_of(n.get("name", "")) if TYPE_MAP.get(n.get("type", "")) == "作品" else "",
            "timeline": [], "works": [], "places": [],
            "relations": [],
            "sources": ([{"label": n.get("source_title", ""), "url": n.get("source_url", "")}]
                        if n.get("source_title") or n.get("source_url") else []),
            "confidence": float(n.get("confidence") or 0.5),
            "status": "待核对",  # 采集包默认待核对；只有 review.json 人工通过才可改
            "media": [],
            "legacy": {"id": old, "type": n.get("type", ""), "topic": n.get("topic", topic_name)},
        }
        STORE["entries"].append(e)
        inserted_nodes += 1
        anchor = None
        anchor_is_new = False
        if e["type"] == "地点" and n.get("lon") is not None and n.get("lat") is not None:
            anchor = {
                "id": nid, "name": e["name"], "modern": n.get("modern", ""),
                "lon": float(n["lon"]), "lat": float(n["lat"]), "dynasty": e["dynasty"],
                "count": 1, "topic_count": 1, "figures": [], "topic": e["topic"],
                "summary": e["summary"],
            }
            STORE["places"].append(anchor)
            anchor_is_new = True
        if anchor is None and e["type"] == "地点":
            g = geo.lookup(e["name"])
            if g and g.get("lon") is not None and g.get("lat") is not None:
                anchor = {
                    "id": nid, "name": e["name"], "modern": g.get("modern", ""),
                    "lon": float(g["lon"]), "lat": float(g["lat"]), "dynasty": e["dynasty"],
                    "count": 1, "topic_count": 1, "figures": [], "topic": e["topic"],
                    "summary": f"地名库匹配（{g.get('source', 'geo')}），待核对",
                }
                STORE["places"].append(anchor)
                anchor_is_new = True
        if anchor is None:
            anchor = find_anchor(e["topic"])
        if anchor is not None:
            e["places"].append({
                "name": anchor["name"], "lon": anchor["lon"], "lat": anchor["lat"],
                "year": "", "note": "采集导入按主题挂靠地图点",
            })
            if not anchor_is_new:
                anchor["count"] = int(anchor.get("count") or 0) + 1
                anchor["topic_count"] = int(anchor.get("topic_count") or 0) + 1

    inserted_edges = skipped = 0
    for x in edges:
        src, tgt = remap.get(x.get("source")), remap.get(x.get("target"))
        if not src or not tgt:
            skipped += 1
            continue
        if src == tgt:
            skipped += 1
            continue
        rel = x.get("relation")
        if rel not in RELS:
            skipped += 1
            continue
        if any(r for r in STORE["relations"]
               if r.get("source") == src and r.get("target") == tgt and r.get("relation") == rel):
            skipped += 1
            continue
        eid = next_edge_id()
        se = next(e for e in STORE["entries"] if e["id"] == src)
        te = next(e for e in STORE["entries"] if e["id"] == tgt)
        ev = x.get("evidence_list") or []
        edge = {
            "id": eid, "topic": x.get("topic", topic_name), "source": src, "target": tgt,
            "source_name": se["name"], "target_name": te["name"],
            "relation": rel, "label": rel,
            "confidence": float(x.get("confidence") or 0.5),
            "status": "待核对",
            "evidence": (ev[0].get("quote") if ev else x.get("evidence", "")) or "",
            "evidence_count": len(ev) if ev else (1 if x.get("evidence") else 0),
        }
        STORE["relations"].append(edge)
        se["relations"].append({"id": eid, "name": te["name"], "type": te["type"],
                                "label": rel, "direction": "out"})
        te["relations"].append({"id": eid, "name": se["name"], "type": se["type"],
                                "label": rel, "direction": "in"})
        inserted_edges += 1

    inserted_media = 0
    MEDIA.mkdir(parents=True, exist_ok=True)
    for m in media:
        old = m.get("node_id") or ""
        nid = remap.get(old)
        if not nid:
            continue
        fname = Path(m.get("file_name") or "").name
        if not fname:
            continue
        try:
            blob = zf.read("media/" + fname)
        except KeyError:
            continue
        target = MEDIA / fname
        target.write_bytes(blob)
        entry = next((e for e in STORE["entries"] if e["id"] == nid), None)
        if entry is not None:
            entry.setdefault("media", []).append({
                "url": m.get("url", ""), "page_url": m.get("page_url", ""),
                "license": m.get("license", "待确认"), "credit": m.get("credit", ""),
                "local": f"/media/{fname}",
            })
        inserted_media += 1

    tc = topic_counts()
    for t in STORE["topics"]:
        c = tc.get(t.get("name"), {"nodes": 0, "edges": 0})
        t["node_count"], t["edge_count"] = c["nodes"], c["edges"]

    return {"inserted": {"topics": 1, "nodes": inserted_nodes, "edges": inserted_edges,
                         "evidence": sum(len(r.get("evidence_list") or []) for r in edges),
                         "media": inserted_media},
            "updated": {"nodes": 0, "edges": 0},
            "skipped": skipped, "errors": [], "remap": remap}


# ---------------- HTTP ----------------
def json_response(handler, obj, status=200, cors=True):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    if cors and CORS_ORIGIN:
        handler.send_header("Access-Control-Allow-Origin", CORS_ORIGIN)
        handler.send_header("Access-Control-Allow-Headers", "Content-Type, X-Import-Token, X-Review-Token")
        handler.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    handler.end_headers()
    handler.wfile.write(body)


def ok(handler, data, message="ok"):
    json_response(handler, {"code": 0, "message": message, "data": data})


def fail(handler, message, error_type="INTERNAL", field=None, status=200):
    json_response(handler, {"code": 1, "message": message,
                            "data": {"error_type": error_type, "field": field}}, status)


class Handler(BaseHTTPRequestHandler):
    server_version = "WenmaiBackend/2.0"

    def log_message(self, fmt, *args):
        print("[backend] " + (fmt % args))

    def end_headers(self):
        # 统一安全响应头；HTTP 环境不设置 HSTS，避免把用户锁死在无 TLS 的地址。
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: https:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "connect-src 'self'; font-src 'self' data:; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        super().end_headers()

    def _client_ip(self) -> str:
        # 默认不信任客户端自报的 X-Forwarded-For；只有明确经反向代理时才设 TRUST_PROXY=1。
        if os.environ.get("TRUST_PROXY", "0") == "1":
            xff = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            if xff:
                return xff
        return self.client_address[0]

    def _limited(self, key: str, limit: int, window: int) -> bool:
        now = time.time()
        with AUTH_LOCK:
            item = RATE.get(key)
            if not item:
                RATE[key] = [now, 1]
                return False
            start, count = item
            if now - start > window:
                RATE[key] = [now, 1]
                return False
            item[1] = count + 1
            return item[1] > limit

    def _check_token(self, expected: str, header: str, label: str) -> bool:
        ip = self._client_ip()
        key = f"auth:{ip}"
        if self._limited(key, 8, 300):
            return fail(self, "尝试次数过多，请 5 分钟后再试", "RATE_LIMIT", status=429) or False
        got = self.headers.get(header) or ""
        if got and hmac.compare_digest(got, expected):
            with AUTH_LOCK:
                RATE.pop(key, None)
            return True
        return fail(self, f"{header} 缺失或错误", "PARAM_INVALID", header, status=401) or False

    def _protected_post(self, path: str) -> bool:
        return path in ("/api/import", "/api/import/package") or path.startswith("/api/ui/")

    def do_OPTIONS(self):
        self.send_response(204)
        if CORS_ORIGIN:
            self.send_header("Access-Control-Allow-Origin", CORS_ORIGIN)
            self.send_header("Access-Control-Allow-Headers",
                             "Content-Type, X-Import-Token, X-Review-Token")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(u.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if path == "/api/corrections":
                if not self._check_token(REVIEW_TOKEN, "X-Review-Token", "校对"):
                    return
            if path.startswith("/api/"):
                return self.api_get(path, q)
            return self.static(path)
        except Exception as e:
            return fail(self, f"服务异常：{e}")

    def api_get(self, path, q):
        if path == "/api/health":
            return ok(self, {"db": "ok", "counts": {"topics": len(STORE["topics"]),
                                                    "nodes": len(STORE["entries"]),
                                                    "edges": len(STORE["relations"])},
                             "llm": "off", "version": APP_VERSION, "time": now()})
        if path == "/api/stats":
            n, e = len(STORE["entries"]), len(STORE["relations"])
            status_count = {"已核对": 0, "待核对": 0, "存疑": 0}
            for x in STORE["entries"] + STORE["relations"]:
                st = x.get("status") or "待核对"
                status_count[st] = status_count.get(st, 0) + 1
            verified = status_count["已核对"]
            evidence_count = sum(
                int(r["evidence_count"]) if "evidence_count" in r
                else (1 if (r.get("evidence") or "").strip() else 0)
                for r in STORE["relations"]
            )
            return ok(self, {
                "total": {"nodes": n, "edges": e, "records": n + e, "evidence": evidence_count,
                          "verified": verified, "verified_ratio": round(verified / max(1, n + e), 3)},
                "by_topic": [{"topic_name": t.get("name"), "node_count": t.get("node_count", 0),
                              "edge_count": t.get("edge_count", 0), "verified_ratio": 0.0}
                             for t in STORE["topics"]],
                "by_status": status_count,
                "by_origin": {"import": n + e},
                "target": {"count_ok": (n + e) > 100, "verified_ok": verified / max(1, n + e) > 0.6,
                           "note": "演示后端：verified 以数据 status 为准"},
                "fetch": {"pending": 0, "accepted": 0, "rejected": 0},
            })
        if path == "/api/ui/facets":
            return ok(self, STORE["facets"])
        if path == "/api/ui/bootstrap":
            # 一次拿全量数据；前端首屏只发一个请求，导入后刷新即可看到新词条/新地图点。
            with STORE_LOCK:
                payload = {
                    "entries": STORE["entries"],
                    "places": STORE["places"],
                    "relations": STORE["relations"],
                    "topics": STORE["topics"],
                    "facets": STORE["facets"],
                }
            return ok(self, payload)
        if path == "/api/ui/topics":
            return ok(self, {"topics": STORE["topics"]})
        if path == "/api/ui/search":
            qq = (q.get("q") or [""])[0]
            fuzzy = (q.get("fuzzy") or ["0"])[0] == "1"
            relation = (q.get("relation") or ["0"])[0] == "1"
            block = [x for x in (q.get("block") or [""])[0].split(",") if x]
            focus = (q.get("focus") or [""])[0]
            return ok(self, do_search(qq, fuzzy, relation, block, focus))
        if path == "/api/geo/geocode":
            name = (q.get("name") or [""])[0]
            found = geo.lookup(name)
            return ok(self, {"query": name, "found": bool(found), "result": found})
        if path.startswith("/api/ui/entries/"):
            eid = path.split("/")[-1]
            e = next((x for x in STORE["entries"] if x.get("id") == eid), None)
            return ok(self, e) if e else fail(self, "词条不存在", "NOT_FOUND")
        if path == "/api/ui/map/points":
            return ok(self, {"points": [p for p in STORE["places"] if p.get("lon") is not None]})
        if path.startswith("/api/ui/graph/"):
            eid = path.split("/")[-1]
            mode = (q.get("mode") or ["ego"])[0]
            e = next((x for x in STORE["entries"] if x.get("id") == eid), None)
            if not e:
                return fail(self, "词条不存在", "NOT_FOUND")
            rels = e.get("relations", [])[: 8 if mode == "ego" else 20]
            ids = {eid}
            nodes = [{"id": e["id"], "name": e["name"], "type": e["type"]}]
            for r in rels:
                rel = next((x for x in STORE["relations"] if x.get("id") == r.get("id")), None)
                if not rel:
                    continue
                oid = rel["source"] if rel["source"] != eid else rel["target"]
                o = next((x for x in STORE["entries"] if x.get("id") == oid), None)
                if o and oid not in ids:
                    ids.add(oid)
                    nodes.append({"id": o["id"], "name": o["name"], "type": o["type"]})
            edges = []
            for rel in STORE["relations"]:
                if rel.get("source") in ids and rel.get("target") in ids:
                    edges.append({"id": rel["id"], "source": rel["source"],
                                  "target": rel["target"], "label": rel.get("label")})
            return ok(self, {"center": eid, "mode": mode, "nodes": nodes, "edges": edges})
        if path.startswith("/api/ui/places/"):
            pid = path.split("/")[-2] if path.endswith("/entries") else path.split("/")[-1]
            p = next((x for x in STORE["places"] if x.get("id") == pid), None)
            if not p:
                return fail(self, "地点不存在", "NOT_FOUND")
            items = [e for e in STORE["entries"]
                     if any(pp.get("name") == p.get("name") for pp in e.get("places", []))]
            return ok(self, {"items": items})

        # legacy 常用
        if path == "/api/topics":
            return ok(self, {"topics": STORE["topics"]})
        if path == "/api/graph":
            topic = (q.get("topic") or [""])[0]
            if not topic:
                return fail(self, "缺少参数 topic", "PARAM_MISSING", "topic")
            items = [e for e in STORE["entries"] if e.get("topic") == topic]
            if not items:
                return fail(self, f"主题「{topic}」暂无数据", "NOT_FOUND")
            ids = {e["id"] for e in items}
            nodes = [{"id": e["id"], "name": e["name"], "type": e.get("subtype") or e.get("type"),
                      "dynasty": e.get("dynasty"), "status": e.get("status"),
                      "source_url": (e.get("sources") or [{}])[0].get("url", ""),
                      "source_title": (e.get("sources") or [{}])[0].get("label", ""),
                      "evidence_count": len(e.get("relations", []))} for e in items]
            edges = [{"id": r["id"], "source": r["source"], "target": r["target"],
                      "relation": r.get("relation"), "evidence": r.get("evidence", ""),
                      "source_url": "", "status": r.get("status"),
                      "confidence": r.get("confidence"), "origin": "import",
                      "evidence_count": 1 if r.get("evidence") else 0}
                     for r in STORE["relations"] if r.get("source") in ids and r.get("target") in ids]
            return ok(self, {"topic": {"id": 1, "name": topic, "summary": ""},
                             "nodes": nodes, "edges": edges,
                             "stats": {"node_count": len(nodes), "edge_count": len(edges)}})
        if path.startswith("/api/evidence/"):
            eid = path.split("/")[-1]
            r = next((x for x in STORE["relations"] if x.get("id") == eid), None)
            if not r:
                return fail(self, "边不存在", "NOT_FOUND")
            ev = ([{"id": 1, "quote": r.get("evidence", ""), "source_title": "",
                    "source_url": "", "locator": "", "quote_type": "原文",
                    "similarity": None, "verified": 1 if r.get("status") == "已核对" else 0}]
                  if r.get("evidence") else [])
            tag = "依据充分" if len(ev) >= 2 else ("单一依据" if ev else "暂无依据")
            return ok(self, {"edge": r, "evidence": ev, "chain": [], "tag": tag})
        if path == "/api/analyze":
            topic = (q.get("topic") or [""])[0]
            items = [e for e in STORE["entries"] if e.get("topic") == topic]
            if not items:
                return fail(self, "主题不存在", "NOT_FOUND")
            return ok(self, {"centrality": [{"id": e["id"], "name": e["name"],
                                            "degree": len(e.get("relations", [])) / 10,
                                            "betweenness": 0, "weight": 0.5} for e in items],
                             "communities": [], "bridges": [], "isolated": [],
                             "path": {"length": 0, "hops": []}})
        if path == "/api/candidates":
            return ok(self, {"missing_evidence": [], "suggested_edges": [], "llm_suggestions": []})
        if path == "/api/fetch_candidates":
            return ok(self, {"candidates": []})
        if path == "/api/corrections":
            arr = json.loads(CORRECTIONS.read_text(encoding="utf-8")) if CORRECTIONS.exists() else []
            return ok(self, {"corrections": arr})
        return fail(self, "未知接口", "NOT_FOUND")

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(u.path)
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            return fail(self, f"上传超过 {MAX_UPLOAD // (1024 * 1024)}MB 上限", "PARAM_INVALID")
        body = self.rfile.read(n) if n else b""
        if self._protected_post(path):
            expected = IMPORT_TOKEN if path in ("/api/import", "/api/import/package") else REVIEW_TOKEN
            header = "X-Import-Token" if path in ("/api/import", "/api/import/package") else "X-Review-Token"
            if not self._check_token(expected, header, "管理"):
                return
        try:
            if path == "/api/import/package":
                token = self.headers.get("X-Import-Token") or ""
                if token != IMPORT_TOKEN:
                    return fail(self, "X-Import-Token 缺失或错误", "PARAM_INVALID", "X-Import-Token")
                if not body:
                    return fail(self, "空 zip", "PARAM_INVALID")
                with zipfile.ZipFile(io.BytesIO(body)) as z:
                    if "data.json" not in z.namelist():
                        return fail(self, "zip 里没有 data.json", "PARAM_INVALID")
                    if "manifest.json" in z.namelist():
                        man = json.loads(z.read("manifest.json").decode("utf-8"))
                        if man.get("format") not in (None, "culture-graph-package"):
                            return fail(self, "manifest.format 不是 culture-graph-package", "PARAM_INVALID")
                    data = json.loads(z.read("data.json").decode("utf-8"))
                    with STORE_LOCK:
                        res = remap_package(data, z)
                        rebuild_facets()
                        save()
                return ok(self, res, "导入完成")

            if path == "/api/import":
                token = self.headers.get("X-Import-Token") or ""
                if token != IMPORT_TOKEN:
                    return fail(self, "X-Import-Token 缺失或错误", "PARAM_INVALID")
                data = json.loads(body.decode("utf-8"))
                with STORE_LOCK:
                    res = remap_package(data, None)
                    rebuild_facets()
                    save()
                return ok(self, res, "导入完成")

            m = re.fullmatch(r"/api/ui/(entries|relations)/([^/]+)/status", path)
            if m:
                token = self.headers.get("X-Review-Token") or ""
                if token != REVIEW_TOKEN:
                    return fail(self, "X-Review-Token 缺失或错误", "PARAM_INVALID")
                kind, oid = m.group(1), urllib.parse.unquote(m.group(2))
                obj = json.loads(body.decode("utf-8") or "{}")
                status = (obj.get("status") or "").strip()
                reviewer = (obj.get("reviewer") or "").strip()
                note = (obj.get("note") or "").strip()
                if status not in VALID_STATUS:
                    return fail(self, "status 只能是 已核对/待核对/存疑", "PARAM_INVALID", "status")
                if not reviewer:
                    return fail(self, "请填写校对/复核人", "PARAM_INVALID", "reviewer")
                with STORE_LOCK:
                    rows = STORE["entries"] if kind == "entries" else STORE["relations"]
                    target = next((x for x in rows if x.get("id") == oid), None)
                    if not target:
                        return fail(self, "对象不存在", "NOT_FOUND")
                    target["status"] = status
                    target["reviewer"] = reviewer
                    target["review_note"] = note
                    target["reviewed_at"] = now()
                    append_review(kind, oid, status, reviewer, note)
                    save()
                return ok(self, target, "状态已更新")

            m = re.fullmatch(r"/api/ui/entries/([^/]+)/topic", path)
            if m:
                token = self.headers.get("X-Review-Token") or ""
                if token != REVIEW_TOKEN:
                    return fail(self, "X-Review-Token 缺失或错误", "PARAM_INVALID")
                obj = json.loads(body.decode("utf-8") or "{}")
                topic = (obj.get("topic") or "").strip()
                if not topic:
                    return fail(self, "topic 不能为空", "PARAM_INVALID", "topic")
                with STORE_LOCK:
                    e = next((x for x in STORE["entries"] if x.get("id") == m.group(1)), None)
                    if not e:
                        return fail(self, "词条不存在", "NOT_FOUND")
                    e["topic"] = topic
                    e["tags"] = [x for x in [e.get("subtype"), e.get("dynasty"), topic] if x]
                    t = next((x for x in STORE["topics"] if x.get("name") == topic), None)
                    if t and t.get("lon") is not None and not any(p.get("lon") is not None for p in e.get("places", [])):
                        e["places"] = [{"name": t["name"], "lon": t["lon"], "lat": t["lat"],
                                        "year": "", "note": "改主题时挂靠"}]
                    tc = topic_counts()
                    for x in STORE["topics"]:
                        c = tc.get(x.get("name"), {"nodes": 0, "edges": 0})
                        x["node_count"], x["edge_count"] = c["nodes"], c["edges"]
                    rebuild_facets()
                    save()
                return ok(self, e, "主题已更新")

            if path == "/api/ui/batch_status":
                token = self.headers.get("X-Review-Token") or ""
                if token != REVIEW_TOKEN:
                    return fail(self, "X-Review-Token 缺失或错误", "PARAM_INVALID")
                obj = json.loads(body.decode("utf-8") or "{}")
                kind = obj.get("kind") or "entries"
                ids = obj.get("ids") or []
                status = (obj.get("status") or "").strip()
                reviewer = (obj.get("reviewer") or "").strip()
                note = (obj.get("note") or "").strip()
                if kind not in ("entries", "relations"):
                    return fail(self, "kind 只能是 entries/relations", "PARAM_INVALID", "kind")
                if status not in VALID_STATUS:
                    return fail(self, "status 只能是 已核对/待核对/存疑", "PARAM_INVALID", "status")
                if not reviewer:
                    return fail(self, "请填写校对/复核人", "PARAM_INVALID", "reviewer")
                if not isinstance(ids, list) or not ids:
                    return fail(self, "ids 不能为空", "PARAM_INVALID", "ids")
                with STORE_LOCK:
                    rows = STORE["entries"] if kind == "entries" else STORE["relations"]
                    by_id = {x.get("id"): x for x in rows}
                    updated = 0
                    for oid in ids[:500]:
                        target = by_id.get(str(oid))
                        if not target:
                            continue
                        target["status"] = status
                        target["reviewer"] = reviewer
                        target["review_note"] = note
                        target["reviewed_at"] = now()
                        append_review(kind, str(oid), status, reviewer, note)
                        updated += 1
                    save()
                return ok(self, {"updated": updated, "kind": kind, "status": status}, f"已批量更新 {updated} 条")

            if path == "/api/ui/topics":
                token = self.headers.get("X-Review-Token") or ""
                if token != REVIEW_TOKEN:
                    return fail(self, "X-Review-Token 缺失或错误", "PARAM_INVALID")
                obj = json.loads(body.decode("utf-8") or "{}")
                name = (obj.get("name") or "").strip()
                if not name:
                    return fail(self, "主题名不能为空", "PARAM_INVALID", "name")
                aliases = obj.get("aliases") or []
                if isinstance(aliases, str):
                    aliases = [x.strip() for x in re.split(r"[,，;；\s]+", aliases) if x.strip()]
                aliases = [str(x).strip() for x in aliases if str(x).strip()]
                summary = (obj.get("summary") or "").strip()
                modern = (obj.get("modern") or "").strip()
                lon = obj.get("lon")
                lat = obj.get("lat")
                if lon not in (None, "") and lat not in (None, ""):
                    try:
                        lon, lat = float(lon), float(lat)
                    except Exception:
                        return fail(self, "经纬度必须是数字", "PARAM_INVALID", "lon")
                else:
                    g = geo.lookup(name)
                    if g:
                        lon, lat = float(g["lon"]), float(g["lat"])
                        modern = modern or g.get("modern", "")
                with STORE_LOCK:
                    t = next((x for x in STORE["topics"] if x.get("name") == name), None)
                    if not t:
                        t = {"name": name, "aliases": [], "summary": "", "node_count": 0,
                             "edge_count": 0, "lon": None, "lat": None, "modern": ""}
                        STORE["topics"].append(t)
                    if aliases:
                        t["aliases"] = aliases
                    if summary:
                        t["summary"] = summary
                    if lon is not None and lat is not None:
                        t["lon"], t["lat"] = lon, lat
                    if modern:
                        t["modern"] = modern
                    if obj.get("create_place", True) and lon is not None and lat is not None:
                        p = next((x for x in STORE["places"] if x.get("name") == name), None)
                        if p:
                            p.update({"lon": lon, "lat": lat, "modern": modern or p.get("modern", ""),
                                      "topic": name})
                        else:
                            STORE["places"].append({
                                "id": "place-" + uuid.uuid4().hex[:10], "name": name,
                                "modern": modern, "lon": lon, "lat": lat, "dynasty": "",
                                "count": 0, "topic_count": 0, "figures": [], "topic": name,
                                "summary": summary or "前端新增主题点",
                            })
                    tc = topic_counts()
                    for x in STORE["topics"]:
                        c = tc.get(x.get("name"), {"nodes": 0, "edges": 0})
                        x["node_count"], x["edge_count"] = c["nodes"], c["edges"]
                    rebuild_facets()
                    save()
                return ok(self, t, "主题已保存")

            if path == "/api/ui/places":
                token = self.headers.get("X-Review-Token") or ""
                if token != REVIEW_TOKEN:
                    return fail(self, "X-Review-Token 缺失或错误", "PARAM_INVALID")
                obj = json.loads(body.decode("utf-8") or "{}")
                name = (obj.get("name") or "").strip()
                topic = (obj.get("topic") or name).strip()
                modern = (obj.get("modern") or "").strip()
                summary = (obj.get("summary") or "人工补点，待核对").strip()
                try:
                    lon = float(obj.get("lon"))
                    lat = float(obj.get("lat"))
                except Exception:
                    return fail(self, "经纬度必须是数字", "PARAM_INVALID", "lon")
                if not name:
                    return fail(self, "地点名不能为空", "PARAM_INVALID", "name")
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    return fail(self, "经纬度超出范围", "PARAM_INVALID", "lon")
                with STORE_LOCK:
                    place = next((p for p in STORE["places"] if p.get("name") == name), None)
                    if place:
                        place.update({"lon": lon, "lat": lat, "modern": modern or place.get("modern", ""),
                                      "topic": topic, "summary": summary,
                                      "geo_source": "manual", "geo_status": "confirmed"})
                    else:
                        place = {"id": "place-" + uuid.uuid4().hex[:10], "name": name,
                                 "modern": modern, "lon": lon, "lat": lat, "dynasty": "",
                                 "count": 0, "topic_count": 0, "figures": [],
                                 "topic": topic, "summary": summary,
                                 "geo_source": "manual", "geo_status": "confirmed"}
                        STORE["places"].append(place)
                    attached = 0
                    if obj.get("attach_topic"):
                        for e in STORE["entries"]:
                            if e.get("topic") != topic:
                                continue
                            if any(p.get("lon") is not None for p in (e.get("places") or [])):
                                continue
                            e.setdefault("places", []).append({
                                "name": name, "lon": lon, "lat": lat, "year": "",
                                "note": "前端人工补点，待核对",
                            })
                            attached += 1
                    place["count"] = sum(1 for e in STORE["entries"]
                                         if any(p.get("name") == name for p in (e.get("places") or [])))
                    place["topic_count"] = sum(1 for e in STORE["entries"] if e.get("topic") == topic)
                    if not any(t.get("name") == topic for t in STORE["topics"]):
                        STORE["topics"].append({"name": topic, "aliases": [], "summary": summary,
                                                "node_count": place["topic_count"], "edge_count": 0,
                                                "lon": lon, "lat": lat, "modern": modern})
                    else:
                        t = next(t for t in STORE["topics"] if t.get("name") == topic)
                        t["lon"], t["lat"] = lon, lat
                        if modern:
                            t["modern"] = modern
                    rebuild_facets()
                    append_review("places", name, "已补点", (obj.get("reviewer") or "前端补点").strip(),
                                  f"{lon},{lat} {'挂接'+str(attached) if attached else ''}")
                    save()
                return ok(self, {"place": place, "attached": attached}, "地图点已保存")

            if path == "/api/corrections":
                if self._limited("corrections:" + self._client_ip(), 5, 60):
                    return fail(self, "提交太频繁，请稍后再试", "RATE_LIMIT", status=429)
                obj = json.loads(body.decode("utf-8"))
                if len((obj.get("reason") or "").strip()) < 5:
                    return fail(self, "理由至少 5 个字", "PARAM_INVALID", "reason")
                # 只保留短文本字段，防止写进超长内容/脚本。
                clean_obj = {k: str(obj.get(k) or "")[:500] for k in ("node_id", "name", "reason", "contact")}
                clean_obj["reason"] = clean_obj["reason"].strip()
                arr = json.loads(CORRECTIONS.read_text(encoding="utf-8")) if CORRECTIONS.exists() else []
                clean_obj["id"] = len(arr) + 1
                clean_obj["status"] = "待处理"
                clean_obj["created_at"] = now()
                arr.append(clean_obj)
                CORRECTIONS.write_text(json.dumps(arr, ensure_ascii=False, indent=2), encoding="utf-8")
                return ok(self, {"id": clean_obj["id"], "status": "待处理"})

            if path == "/api/nodes":
                obj = json.loads(body.decode("utf-8"))
                if obj.get("type") not in TYPE_MAP:
                    return fail(self, "type 不在枚举内", "PARAM_INVALID", "type")
                topic = obj.get("topic") or "未命名主题"
                exist = next((e for e in STORE["entries"]
                              if e.get("topic") == topic and e.get("name") == obj.get("name")
                              and e.get("subtype") == obj.get("type")), None)
                if exist:
                    return fail(self, f"已存在：{exist['id']}", "DUPLICATE")
                nid = next_node_id()
                STORE["entries"].append({
                    "id": nid, "name": obj.get("name", ""), "type": TYPE_MAP[obj["type"]],
                    "subtype": obj["type"], "topic": topic, "dynasty": obj.get("dynasty", ""),
                    "years": "", "aliases": [], "summary": obj.get("note", ""),
                    "tags": [obj["type"], obj.get("dynasty", ""), topic],
                    "genre": genre_of(obj.get("name", "")) if TYPE_MAP[obj["type"]] == "作品" else "",
                    "timeline": [], "works": [], "places": [], "relations": [],
                    "sources": ([{"label": obj.get("source_title", ""), "url": obj.get("source_url", "")}]
                                if obj.get("source_title") or obj.get("source_url") else []),
                    "confidence": 0.5, "status": obj.get("status") or "待核对",
                    "media": [], "legacy": {"id": nid, "type": obj["type"], "topic": topic},
                })
                save()
                return ok(self, {"id": nid, "status": obj.get("status") or "待核对"})

            if path == "/api/edges":
                obj = json.loads(body.decode("utf-8"))
                src = next((e for e in STORE["entries"] if e["id"] == obj.get("source")), None)
                tgt = next((e for e in STORE["entries"] if e["id"] == obj.get("target")), None)
                if not src or not tgt:
                    return fail(self, "source/target 不存在", "PARAM_INVALID")
                if src["id"] == tgt["id"]:
                    return fail(self, "source 与 target 不能相同", "PARAM_INVALID")
                if obj.get("relation") not in RELS:
                    return fail(self, "relation 不在枚举内", "PARAM_INVALID", "relation")
                evs = obj.get("evidence_list") or []
                if obj.get("status") == "已核对" and not evs and not obj.get("evidence"):
                    return fail(self, "请先补充依据", "EVIDENCE_REQUIRED")
                eid = next_edge_id()
                rel = {"id": eid, "topic": obj.get("topic") or src.get("topic"),
                       "source": src["id"], "target": tgt["id"],
                       "source_name": src["name"], "target_name": tgt["name"],
                       "relation": obj["relation"], "label": obj["relation"],
                       "confidence": float(obj.get("confidence") or 0.5),
                       "status": obj.get("status") or "待核对",
                       "evidence": (evs[0].get("quote") if evs else obj.get("evidence", "")) or ""}
                STORE["relations"].append(rel)
                src["relations"].append({"id": eid, "name": tgt["name"], "type": tgt["type"],
                                         "label": rel["relation"], "direction": "out"})
                tgt["relations"].append({"id": eid, "name": src["name"], "type": src["type"],
                                         "label": rel["relation"], "direction": "in"})
                save()
                return ok(self, {"id": eid, "evidence_ids": []})

            if path == "/api/auto_fetch":
                return fail(self, "演示后端未实现抓取；请用 crawler/ 采集台", "FETCH_FAILED")
            return fail(self, "未知接口", "NOT_FOUND")
        except zipfile.BadZipFile:
            return fail(self, "不是合法 zip", "PARAM_INVALID")
        except Exception as e:
            return fail(self, f"导入/写入失败：{e}", "INTERNAL")

    def static(self, path: str):
        if path.startswith("/media/"):
            target = (MEDIA / path[len("/media/"):]).resolve()
            if not str(target).startswith(str(MEDIA.resolve())) or not target.exists() or target.is_dir():
                return fail(self, "图片不存在", "NOT_FOUND", status=404)
            data = target.read_bytes()
            ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if not DIST.exists():
            return fail(self, "前端 dist 不存在；先 pnpm build", "NOT_FOUND", status=404)
        target = (DIST / (path.lstrip("/") or "index.html")).resolve()
        if not str(target).startswith(str(DIST)) or not target.exists() or target.is_dir():
            target = DIST / "index.html"
        data = target.read_bytes()
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or ctype.endswith("javascript") else ""))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class WebServer(ThreadingHTTPServer):
    # Linux 允许重启时复用 TIME_WAIT 端口；Windows 保持关闭，
    # 否则两个进程能绑同一端口，本地 bat 会误判“已启动”。
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def _try_server(host: str, preferred: int):
    last = None
    for p in range(preferred, preferred + 20):
        try:
            return WebServer((host, p), Handler), p
        except OSError as e:
            last = e
    raise RuntimeError(f"端口 {preferred}–{preferred + 19} 都被占用：{last}")


def main():
    load()
    host = os.environ.get("BACKEND_HOST", "127.0.0.1")
    preferred = int(os.environ.get("BACKEND_PORT", "5000"))
    # 显式指定端口（systemd/生产）时不要偷偷换端口，否则 Nginx 反代会打到错的端口。
    explicit = "BACKEND_PORT" in os.environ
    if explicit:
        try:
            srv = WebServer((host, preferred), Handler)
        except OSError as e:
            print(f"[ERROR] 端口 {preferred} 被占用：{e}", flush=True)
            print("生产环境请释放该端口，或同时改 BACKEND_PORT 和 Nginx upstream。", flush=True)
            raise SystemExit(1)
        port = preferred
    else:
        srv, port = _try_server(host, preferred)
    url = f"http://{host}:{port}"
    print("=" * 64, flush=True)
    print("  文脉山河 · 后端 v" + APP_VERSION, flush=True)
    print(f"  打开：{url}", flush=True)
    if port != preferred:
        print(f"  提示：{preferred} 被占用，已自动改用 {port}", flush=True)
    print(f"  API：{url}/api/health", flush=True)
    print(f"  导入：{url}/admin", flush=True)
    print(f"  前端：{'已托管 dist' if DIST.exists() else '⚠ 缺 frontend/dist，先 pnpm build'}", flush=True)
    print(f"  IMPORT_TOKEN：{'已改' if IMPORT_TOKEN != 'change-me-before-deploy' else '⚠ 仍是默认值，请改'}", flush=True)
    print("  保持窗口打开；Ctrl+C 停止", flush=True)
    print("=" * 64, flush=True)
    if os.environ.get("OPEN_BROWSER", "1") != "0":
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止", flush=True)
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()


