# -*- coding: utf-8 -*-
"""种子 → 数据片段：给名字分配 id，补默认值。

种子格式（人写）：
  {"topic":"徽州","aliases":["新安"],"modern":"黄山市歙县",
   "nodes":[{"name":"徽州","type":"地点","dynasty":"不详","hint":"..."}],
   "edges":[{"from":"徽州","relation":"记载","to":"...","hint":"..."}]}

产出（机器读）：
  标准 data 片段，节点 source_url 留空，等查证补。
"""
import json, re
from .core import load, dump, TYPES, RELS

NID = re.compile(r"^n(\d+)$")
EID = re.compile(r"^e(\d+)$")


def max_ids(existing_paths):
    n = e = 0
    for p in existing_paths or []:
        d = load(p)
        for x in d.get("nodes") or []:
            m = NID.match(x["id"])
            if m:
                n = max(n, int(m.group(1)))
        for x in d.get("edges") or []:
            m = EID.match(x["id"])
            if m:
                e = max(e, int(m.group(1)))
    return n, e


def run(seed_path, out, existing=None):
    s = load(seed_path)
    topic = (s.get("topic") or "").strip()
    if not topic:
        raise SystemExit("种子缺 topic")
    n0, e0 = max_ids(existing or [])
    n0 = max(n0, 10000)
    e0 = max(e0, 10000)

    name2id, nodes = {}, []
    for i, item in enumerate(s.get("nodes") or [], 1):
        nm = (item.get("name") or "").strip()
        if not nm:
            raise SystemExit("种子里有空节点名")
        if nm in name2id:
            raise SystemExit(f"种子节点重名：{nm}")
        if item.get("type") not in TYPES:
            raise SystemExit(f"{nm} 的 type 不在枚举内：{item.get('type')}")
        nid = f"n{n0+i:05d}"
        name2id[nm] = nid
        nodes.append({
            "id": nid, "topic": topic, "name": nm, "type": item["type"],
            "dynasty": item.get("dynasty") or "不详",
            "source_url": "", "source_title": "",
            "status": "待核对", "confidence": 0.5,
            "note": item.get("hint") or "",
        })

    edges = []
    for i, item in enumerate(s.get("edges") or [], 1):
        a, b, rel = item.get("from"), item.get("to"), item.get("relation")
        for nm in (a, b):
            if nm not in name2id:
                raise SystemExit(f"边引用了不存在的节点：{nm}")
        if rel not in RELS:
            raise SystemExit(f"关系不在枚举内：{rel}")
        edges.append({
            "id": f"e{e0+i:05d}", "topic": topic,
            "source": name2id[a], "target": name2id[b], "relation": rel,
            "evidence": item.get("hint") or "",
            "source_url": "", "status": "待核对", "confidence": 0.5,
        })

    data = {"topics": [{"name": topic,
                        "aliases": s.get("aliases") or [],
                        "summary": s.get("summary") or ""}],
            "nodes": nodes, "edges": edges}
    dump(data, out)
    print(f"{topic}：{len(nodes)} 节点 / {len(edges)} 边 → {out}")
    print("下一步：run.py quotes 补引文（source_url 还是空的，会按名字去搜）")
    return data
