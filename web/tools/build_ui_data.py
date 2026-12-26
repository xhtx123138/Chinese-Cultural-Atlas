# -*- coding: utf-8 -*-
"""把 legacy 的 138 条数据转换成「文脉山河」可直接用的 UI 数据。

输出：
  data/data-3topics.v2.json    legacy 结构（138 + 2 地点 + 1 条记载边 = 140 条）
  data/ui/entries.json         Entry[]（人物/地点/作品/事件，含 timeline/works/places/relations/sources）
  data/ui/places.json          PlacePoint[]（地图点）
  data/ui/relations.json       关系边
  data/ui/topics.json          主题卡
  data/ui/facets.json          朝代/类型/体裁/来源筛选项

只做“结构化 + 映射”，不改原文；新增的 2 个地点/1 条边在脚本里写死并注明理由。
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # 课题8/
SRC = ROOT / "爬取数据程序与提示词" / "handoff" / "data" / "data-3topics.json"
OUT = ROOT / "课题8-v2" / "data"

TYPE_MAP = {
    "人物": "人物",
    "地点": "地点",
    "文献": "作品",
    "书法作品": "作品",
    "临本": "作品",
    "事件": "事件",
}

COORDS = {
    "兰亭": (120.49, 29.93, "浙江绍兴"),
    "绍兴兰亭": (120.49, 29.93, "浙江绍兴"),
    "会稽": (120.58, 30.00, "浙江绍兴"),
    "黄州": (114.87, 30.45, "湖北黄冈"),
    "黄冈": (114.87, 30.45, "湖北黄冈"),
    "东坡雪堂": (114.87, 30.45, "湖北黄冈"),
    "承天寺": (114.87, 30.45, "湖北黄冈"),
    "赤壁（黄州）": (114.87, 30.45, "湖北黄冈"),
    "庐山": (115.98, 29.55, "江西九江"),
    "西林寺": (115.98, 29.55, "江西九江"),
    "香炉峰": (115.98, 29.55, "江西九江"),
    "白鹿洞书院": (116.00, 29.53, "江西九江"),
    "昭陵": (108.68, 34.58, "陕西礼泉"),
    "长安": (108.94, 34.34, "陕西西安"),
}

YEARS = {
    "王羲之": "303—361（一说 321—379）",
    "苏轼": "1037—1101",
    "李白": "701—762",
    "白居易": "772—846",
    "陶渊明": "365—427",
    "慧远": "334—416",
    "唐太宗": "598—649",
    "欧阳询": "557—641",
    "虞世南": "558—638",
    "褚遂良": "596—658",
    "赵孟頫": "1254—1322",
    "乾隆": "1711—1799",
    "黄庭坚": "1045—1105",
    "苏辙": "1039—1112",
    "沈周": "1427—1509",
    "朱熹": "1130—1200",
    "桑世昌": "约 12 世纪",
    "冯承素": "7 世纪",
}

ALIASES = {
    "兰亭集序": ["兰亭序", "兰亭集序", "禊帖", "临河序"],
    "神龙本（冯承素摹本）": ["神龙本", "冯承素摹本"],
    "定武本": ["定武兰亭"],
    "绍兴兰亭": ["兰亭"],
    "黄州": ["黄冈"],
    "庐山": ["匡庐", "匡山"],
    "王羲之": ["王右军", "逸少"],
    "苏轼": ["苏东坡", "东坡"],
    "唐太宗": ["李世民"],
    "兰亭雅集": ["兰亭修禊", "永和九年兰亭会"],
    "萧翼赚兰亭": ["萧翼赚兰亭故事"],
}

YEAR_HINT = {
    "兰亭雅集": "永和九年（353）",
    "萧翼赚兰亭": "唐贞观年间",
    "兰亭八柱": "清乾隆年间",
    "元丰五年寒食": "元丰五年（1082）",
    "赤壁之游": "元丰五年（1082）",
    "白鹿洞书院揭示": "南宋淳熙六年（1179）",
}

GENRE_RULES = [
    ("序", r"序$"), ("诗", r"诗$"), ("词", r"词$"), ("赋", r"赋$"),
    ("记", r"记$"), ("帖", r"帖$"), ("碑", r"碑$"), ("志", r"志$"),
    ("传", r"传$"), ("考", r"考$"), ("录", r"录$"), ("表", r"表$"),
    ("铭", r"铭$"), ("赞", r"赞$"), ("论", r"论$"), ("说", r"说$"),
    ("图", r"图$"), ("跋", r"跋$"),
]


def genre_of(name: str) -> str:
    for label, pat in GENRE_RULES:
        if re.search(pat, name or ""):
            return label
    if re.search(r"诗", name or ""):
        return "诗"
    if re.search(r"文|集", name or ""):
        return "文集"
    return ""


def coords_of(name: str):
    v = COORDS.get(name)
    return (v[0], v[1], v[2]) if v else (None, None, "")


def main() -> None:
    d = json.loads(SRC.read_text(encoding="utf-8-sig"))
    topics = d["topics"]
    nodes = d["nodes"]
    edges = d["edges"]

    # ---- 补 2 个地点 + 1 条“序文自述”的记载边 ----
    have = {n["id"] for n in nodes}
    if "n0028" not in have:
        nodes.append({
            "id": "n0028", "topic": "兰亭", "name": "绍兴兰亭", "type": "地点",
            "dynasty": "不详",
            "source_url": "https://zh.wikisource.org/wiki/%E8%98%AD%E4%BA%AD%E9%9B%86%E5%BA%8F",
            "source_title": "《兰亭集序》首段", "status": "存疑", "confidence": 0.5,
            "note": "今绍兴兰亭；现存为后世重建的纪念地，是否东晋原址有争议。",
        })
    if "n0029" not in have:
        nodes.append({
            "id": "n0029", "topic": "兰亭", "name": "昭陵", "type": "地点",
            "dynasty": "唐", "source_url": "https://zh.wikisource.org",
            "source_title": "《旧唐书》", "status": "存疑", "confidence": 0.5,
            "note": "唐太宗陵；真迹是否随葬未获考古证实，保留为孤立节点。",
        })
    if not any(e["id"] == "e0028" for e in edges):
        edges.append({
            "id": "e0028", "topic": "兰亭", "source": "n0002", "target": "n0028",
            "relation": "记载",
            "evidence": "序文自述“会于会稽山阴之兰亭”，可证兰亭与雅集的空间关系。",
            "source_url": "https://zh.wikisource.org/wiki/%E8%98%AD%E4%BA%AD%E9%9B%86%E5%BA%8F",
            "status": "待核对", "confidence": 0.6,
            "evidence_list": [{
                "quote": "永和九年，岁在癸丑，暮春之初，会于会稽山阴之兰亭，修禊事也。",
                "source_title": "《兰亭集序》", "source_url": "https://zh.wikisource.org/wiki/%E8%98%AD%E4%BA%AD%E9%9B%86%E5%BA%8F",
                "locator": "首段", "quote_type": "原文",
            }],
        })

    node_by_id = {n["id"]: n for n in nodes}
    edge_by_id = {e["id"]: e for e in edges}
    incident = defaultdict(list)
    for e in edges:
        incident[e["source"]].append(e)
        incident[e["target"]].append(e)

    # 证据：按边取第一条 quote
    first_quote = {}
    for e in edges:
        evs = e.get("evidence_list") or []
        first_quote[e["id"]] = (evs[0].get("quote") if evs else (e.get("evidence") or ""))[:300]

    entries = []
    for n in nodes:
        typ = TYPE_MAP.get(n.get("type"), "作品")
        rels = []
        places = []
        works = []
        sources = []
        timeline = []
        seen_src = set()

        def add_source(title, url):
            if not title and not url:
                return
            key = (title or "", url or "")
            if key in seen_src:
                return
            seen_src.add(key)
            sources.append({"label": title or "来源", "url": url or ""})

        add_source(n.get("source_title"), n.get("source_url"))
        for e in incident.get(n["id"], []):
            other_id = e["target"] if e["source"] == n["id"] else e["source"]
            other = node_by_id.get(other_id) or {}
            direction = "out" if e["source"] == n["id"] else "in"
            rels.append({
                "id": e["id"], "name": other.get("name", ""),
                "type": TYPE_MAP.get(other.get("type"), "作品"),
                "label": e.get("relation", ""), "direction": direction,
            })
            if other.get("type") == "地点":
                lon, lat, modern = coords_of(other.get("name", ""))
                if lon is not None:
                    places.append({"name": other.get("name", ""), "lon": lon, "lat": lat,
                                   "note": other.get("note", ""), "modern": modern})
            if other.get("type") in ("文献", "书法作品", "临本"):
                # 人物条目才把“创作/临摹”的对象当代表作；作品条目只列自己。
                if typ == "人物" and e.get("relation") in ("创作", "临摹"):
                    works.append({"title": other.get("name", ""), "line": first_quote.get(e["id"], ""),
                                  "relation": e.get("relation", "")})
            if n.get("type") == "地点":
                lon, lat, modern = coords_of(n.get("name", ""))
                if lon is not None:
                    places.append({"name": n.get("name", ""), "lon": lon, "lat": lat,
                                   "note": n.get("note", ""), "modern": modern})
            add_source(other.get("source_title"), other.get("source_url"))
            for ev in (e.get("evidence_list") or []):
                add_source(ev.get("source_title"), ev.get("source_url"))
            year = YEAR_HINT.get(other.get("name", "")) or YEAR_HINT.get(n.get("name", "")) or (other.get("dynasty") or n.get("dynasty") or "")
            if year and len(timeline) < 10:
                timeline.append({"year": year, "text": f"{e.get('relation','')} · {other.get('name','')}".strip(" ·"),
                                 "place": next((p["name"] for p in places), "")})

        # 作品自身也算一个 work
        if typ == "作品":
            works = [{"title": n.get("name", ""), "line": "", "relation": "本条目"}]

        # 主题锚点：没有地点时补一个主题地点，避免地图空白
        if not places and typ in ("人物", "作品", "事件"):
            topic_name = n.get("topic", "")
            lon, lat, modern = coords_of(topic_name)
            if lon is not None:
                places.append({"name": topic_name, "lon": lon, "lat": lat,
                               "note": f"{topic_name}主题锚点", "modern": modern})

        entries.append({
            "id": n["id"],
            "name": n.get("name", ""),
            "type": typ,
            "subtype": n.get("type", ""),
            "topic": n.get("topic", ""),
            "dynasty": n.get("dynasty", ""),
            "years": YEARS.get(n.get("name", ""), ""),
            "aliases": ALIASES.get(n.get("name", ""), []),
            "summary": (n.get("note") or "").strip() or f"{n.get('dynasty','')}{n.get('type','')}".strip(),
            "tags": list(dict.fromkeys([x for x in [n.get("type", ""), n.get("dynasty", ""), n.get("topic", "")] if x])),
            "genre": genre_of(n.get("name", "")) if typ == "作品" else "",
            "timeline": timeline,
            "works": works[:8],
            "places": places[:8],
            "relations": rels,
            "sources": sources[:12],
            "confidence": n.get("confidence", 0.5),
            "status": n.get("status", "待核对"),
            "media": [],
            "legacy": {"id": n["id"], "type": n.get("type", ""), "topic": n.get("topic", "")},
        })

    # 地点点：地点条目 + 主题锚点
    topic_people = {t["name"]: [e["name"] for e in entries if e["topic"] == t["name"] and e["type"] == "人物"]
                    for t in topics}
    topic_counts = {t["name"]: sum(1 for e in entries if e["topic"] == t["name"]) for t in topics}
    places_out = []
    used_topics = set()
    for ent in entries:
        if ent["type"] == "地点":
            lon, lat, modern = coords_of(ent["name"])
            if lon is None:
                continue
            figures = sorted({r["name"] for r in ent["relations"] if r["type"] == "人物"})
            if not figures and (ent["name"] == ent["topic"] or ent["name"] == "绍兴兰亭"):
                figures = topic_people.get(ent["topic"], [])[:6]
            places_out.append({
                "id": ent["id"], "name": ent["name"], "modern": modern or ent["summary"][:20],
                "lon": lon, "lat": lat, "dynasty": ent["dynasty"],
                "count": max(1, len(ent["relations"])),
                "topic_count": topic_counts.get(ent["topic"], 1),
                "figures": figures[:6], "topic": ent["topic"], "summary": ent["summary"],
            })
            used_topics.add(ent["topic"])
    for t in topics:
        name = t["name"]
        if name in used_topics:
            continue
        lon, lat, modern = coords_of(name)
        if lon is None:
            continue
        places_out.append({
            "id": "topic-" + name, "name": name, "modern": modern,
            "lon": lon, "lat": lat, "dynasty": "—",
            "count": topic_counts.get(name, 0),
            "topic_count": topic_counts.get(name, 0),
            "figures": topic_people.get(name, [])[:6],
            "topic": name, "summary": t.get("summary", ""),
        })

    relations_out = []
    for e in edges:
        relations_out.append({
            "id": e["id"], "topic": e["topic"],
            "source": e["source"], "target": e["target"],
            "source_name": node_by_id.get(e["source"], {}).get("name", ""),
            "target_name": node_by_id.get(e["target"], {}).get("name", ""),
            "relation": e.get("relation", ""),
            "label": e.get("relation", ""),
            "confidence": e.get("confidence", 0.5),
            "status": e.get("status", "待核对"),
            "evidence": first_quote.get(e["id"], ""),
            "evidence_count": len(e.get("evidence_list") or []),
        })

    topics_out = []
    for t in topics:
        name = t["name"]
        ts = [e for e in entries if e["topic"] == name]
        lon, lat, modern = coords_of(name)
        topics_out.append({
            "name": name, "aliases": t.get("aliases", []), "summary": t.get("summary", ""),
            "node_count": len(ts), "edge_count": sum(1 for e in edges if e["topic"] == name),
            "lon": lon, "lat": lat, "modern": modern,
        })

    facets = {
        "types": sorted({e["type"] for e in entries}),
        "subtypes": sorted({e["subtype"] for e in entries if e["subtype"]}),
        "dynasties": sorted({e["dynasty"] for e in entries if e["dynasty"]}),
        "genres": sorted({e["genre"] for e in entries if e["genre"]}),
        "sources": sorted({s["label"] for e in entries for s in e["sources"] if s["label"]}),
        "topics": [t["name"] for t in topics],
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ui").mkdir(parents=True, exist_ok=True)
    (OUT / "data-3topics.v2.json").write_text(json.dumps(
        {"topics": topics, "nodes": nodes, "edges": edges}, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "ui" / "entries.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "ui" / "places.json").write_text(json.dumps(places_out, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "ui" / "relations.json").write_text(json.dumps(relations_out, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "ui" / "topics.json").write_text(json.dumps(topics_out, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "ui" / "facets.json").write_text(json.dumps(facets, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"nodes {len(nodes)} edges {len(edges)} records {len(nodes)+len(edges)}")
    print(f"entries {len(entries)} places {len(places_out)} relations {len(relations_out)}")

    # 人工资料（docx）是 UI 层的增量；原文件还在时，重建后自动合并，避免被覆盖。
    try:
        from merge_human_docx import DOCX as HUMAN_DOCX, main as merge_human
        if HUMAN_DOCX.exists():
            print("merging human docx ...")
            merge_human()
        else:
            print("human docx not found; UI remains base only")
    except Exception as e:
        print("human docx merge skipped:", e)

    print("types", Counter(e["type"] for e in entries))
    print("out", OUT)


if __name__ == "__main__":
    main()
