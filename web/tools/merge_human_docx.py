# -*- coding: utf-8 -*-
"""把《移动研讨课（人工数据收集）.docx》里的文字/图片并入网页 UI 数据。

运行：
    python tools/merge_human_docx.py "D:\\...\\移动研讨课（人工数据收集）.docx"

幂等：已存在的词条/边/图片不会重复追加；只补缺。
"""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
UI = DATA / "ui"
MEDIA = DATA / "media" / "human"
DOCX = ROOT.parent / "资料" / "移动研讨课（人工数据收集）.docx"

CREDIT = "移动研讨课（人工数据收集）.docx"
LICENSE = "已授权：人工数据提供者确认，可用于本课程网站展示"
AUTHORIZED_AT = "2026-10-20"
AUTHORIZED_BY = "人工数据提供者"


def load(name: str):
    return json.loads((UI / f"{name}.json").read_text(encoding="utf-8"))


def save(name: str, data) -> None:
    (UI / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def media(local: str, page_url: str = "", credit: str = CREDIT) -> dict:
    return {"url": page_url, "page_url": page_url, "license": LICENSE,
            "authorized": True, "authorized_at": AUTHORIZED_AT,
            "authorized_by": AUTHORIZED_BY, "credit": credit, "local": local}


def source(label: str, url: str) -> dict:
    return {"label": label, "url": url}


def add_source(entry: dict, label: str, url: str) -> None:
    if not any((s.get("url") == url and s.get("label") == label) or (url and s.get("url") == url)
               for s in entry.get("sources", [])):
        entry.setdefault("sources", []).append(source(label, url))


def add_media(entry: dict, m: dict) -> None:
    if not any(x.get("local") == m.get("local") for x in entry.get("media", [])):
        entry.setdefault("media", []).append(m)


def anchor(places: list[dict], topic: str, name: str = "") -> dict:
    for p in places:
        if name and p.get("name") == name:
            return p
    for p in places:
        if p.get("name") == topic or p.get("topic") == topic:
            return p
    return {"name": topic, "lon": None, "lat": None, "modern": ""}


def main() -> None:
    docx = DOCX
    if not docx.exists():
        raise SystemExit(f"找不到 {docx}")

    entries: list[dict] = load("entries")
    places: list[dict] = load("places")
    relations: list[dict] = load("relations")
    topics: list[dict] = load("topics")
    facets: dict = load("facets")
    by_id = {e["id"]: e for e in entries}
    existing_ids = set(by_id)

    # 人工数据提供者已确认：全部人工图片授权通过，统一打标并留审计文件。
    authorized = []
    for e in entries:
        for m in e.get("media", []):
            if str(m.get("local", "")).startswith("/media/human/"):
                m["license"] = LICENSE
                m["authorized"] = True
                m["authorized_at"] = AUTHORIZED_AT
                m["authorized_by"] = AUTHORIZED_BY
                authorized.append({"local": m["local"], "entry_id": e["id"],
                                   "entry_name": e["name"], "credit": m.get("credit", ""),
                                   "authorized_at": AUTHORIZED_AT, "authorized_by": AUTHORIZED_BY})
    (DATA / "media").mkdir(parents=True, exist_ok=True)
    (DATA / "media" / "authorizations.json").write_text(
        json.dumps({"scope": "本课程网站/课堂展示", "authorized_at": AUTHORIZED_AT,
                    "authorized_by": AUTHORIZED_BY, "items": authorized},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 图片 ----------
    MEDIA.mkdir(parents=True, exist_ok=True)
    names = {
        "image1.jpeg": "shenlongben.jpeg",
        "image2.jpeg": "zhuwenming-lanting.jpeg",
        "image3.jpeg": "lanting-duanyan.jpeg",
        "image4.png": "lanting-mo.png",
        "image5.jpeg": "hanshi-tie-1.jpeg",
        "image6.jpeg": "hanshi-tie-2.jpeg",
        "image7.jpeg": "lushan-gaotu.jpeg",
        "image8.png": "baoshichen-lushan.png",
        "image9.png": "huiji-tie.png",
        "image10.png": "zhaozhiqian-yin.png",
    }
    with zipfile.ZipFile(docx) as z:
        for src, dst in names.items():
            target = MEDIA / dst
            if not target.exists():
                target.write_bytes(z.read(f"word/media/{src}"))
    local = {k: f"/media/human/{v}" for k, v in names.items()}

    # ---------- 已有词条：补摘要 / 图片 / 出处 ----------
    if "n0004" in by_id:
        e = by_id["n0004"]
        if "楮纸两幅拼接" not in e.get("summary", ""):
            e["summary"] = ("楮纸两幅拼接，卷首有“神龙”半印；引首乾隆御题“晋唐心印”；"
                            "前纸13行较松、后纸15行趋紧，摹临结合；故宫博物院藏。")
        add_source(e, "中华珍宝馆（人工资料）", "https://g2.ltfc.net")
        add_media(e, media(local["image1.jpeg"], "https://g2.ltfc.net"))

    if "n0025" in by_id:
        e = by_id["n0025"]
        e["summary"] = ("明祝允明书兰亭叙、文徵明补图合卷；纸本长卷设色，辽宁省博物馆藏；"
                        "引首篆书“兰亭”，卷后有文徵明自题及清王澍跋（人工资料，待核）。")
        add_source(e, "中华珍宝馆（人工资料）", "https://g2.ltfc.net")
        add_media(e, media(local["image2.jpeg"], "https://g2.ltfc.net"))

    if "n0141" in by_id:
        e = by_id["n0141"]
        e["summary"] = ("纸本手卷水墨 34.2×199.5cm；行书十七行、一百二十九字；"
                        "苏轼贬黄州第三年寒食节所作二诗手稿；台北故宫博物院藏；"
                        "卷后有黄庭坚跋（人工资料，待核）。")
        add_source(e, "中华珍宝馆（人工资料）", "https://g2.ltfc.net")
        add_media(e, media(local["image5.jpeg"], "https://g2.ltfc.net"))
        add_media(e, media(local["image6.jpeg"], "https://g2.ltfc.net"))

    if "n0241" in by_id:
        e = by_id["n0241"]
        e["type"] = "作品"
        e["subtype"] = "绘画"
        e["tags"] = [x for x in e.get("tags", []) if x not in ("书法作品", "类型待定")]
        if "绘画" not in e["tags"]:
            e["tags"].insert(0, "绘画")
        e["summary"] = ("明沈周为老师陈宽七十寿作；纸本立轴浅绛，台北故宫博物院藏；"
                        "绘庐山崇山峻岭、飞瀑红树，以庐山崇高赞誉其师（人工资料，待核）。")
        add_source(e, "中华珍宝馆（人工资料）", "https://g2.ltfc.net")
        add_media(e, media(local["image7.jpeg"], "https://g2.ltfc.net"))

    if "n0242" in by_id:
        e = by_id["n0242"]
        add_source(e, "中华珍宝馆（人工资料）", "https://g2.ltfc.net")
        add_media(e, media(local["image8.png"], "https://g2.ltfc.net"))

    if "n0139" in by_id:
        by_id["n0139"]["summary"] = ("清乾隆十四年（1749）王勍修、靖道谟纂，二十卷十四册，刻本；"
                                     "国家图书馆藏，索书号 FGFZ 地260.87 134（人工资料，待核）。")

    if "n0234" in by_id:
        by_id["n0234"]["summary"] = ("清徐湘潭撰，嘉庆间刻本，一册；国家图书馆藏，"
                                     "索书号 FGFZ 地825 865（人工资料，待核）。")

    if "n0235" in by_id:
        e = by_id["n0235"]
        e["summary"] = "魏晋王乔之《奉和慧远游庐山诗》，四言/五言古诗；据搜韵人工资料录入。"
        e["works"] = [{"title": "奉和慧远游庐山诗", "line": "超游罕神遇，妙善自玄同。彻彼虚明域，暧然尘有封。", "relation": "本条目"}]

    # ---------- 新词条 ----------
    def add_entry(eid: str, name: str, typ: str, subtype: str, topic: str, dynasty: str,
                  summary: str, src: tuple[str, str], imgs: list[dict] | None = None,
                  place_name: str = "", aliases: list[str] | None = None,
                  works: list[dict] | None = None) -> dict:
        if eid in by_id:
            if works:
                by_id[eid]["works"] = works
            return by_id[eid]
        a = anchor(places, topic, place_name)
        e = {
            "id": eid, "name": name, "type": typ, "subtype": subtype, "topic": topic,
            "dynasty": dynasty, "years": "", "aliases": aliases or [],
            "summary": summary, "tags": [x for x in [subtype, dynasty, topic] if x],
            "genre": "", "timeline": [], "works": works or [],
            "places": ([{"name": a["name"], "lon": a.get("lon"), "lat": a.get("lat"),
                         "note": "人工资料挂靠", "modern": a.get("modern", "")}]
                       if a.get("lon") is not None else []),
            "relations": [], "sources": [source(src[0], src[1])],
            "confidence": 0.5, "status": "待核对", "media": imgs or [],
            "legacy": {"id": eid, "type": subtype, "topic": topic},
        }
        entries.append(e)
        by_id[eid] = e
        return e

    add_entry("n0030", "兰亭端砚", "作品", "器物", "兰亭", "宋",
              "宋代兰亭端砚；识典古籍人工资料；形制、尺寸、递藏待补。",
              ("识典古籍（人工资料）", "https://www.shidianguji.com"),
              [media(local["image3.jpeg"], "https://www.shidianguji.com")], "绍兴兰亭")
    add_entry("n0031", "乾隆款兰亭修禊墨", "作品", "器物", "兰亭", "清",
              "清乾隆款各式白御墨之“兰亭修禊墨”；中国珍宝馆人工资料；尺寸、款识待补。",
              ("中华珍宝馆（人工资料）", "https://g2.ltfc.net"),
              [media(local["image4.png"], "https://g2.ltfc.net")], "绍兴兰亭")
    add_entry("n0143", "漫问相里黄州", "作品", "诗歌", "黄州", "唐",
              "唐元结五言古诗；东邻渔父、西邻山僧，写黄州相里风土；据搜韵人工资料录入。",
              ("搜韵（人工资料）", "https://sou-yun.cn"), [], "黄州",
              works=[{"title": "漫问相里黄州", "line": "东邻有渔父，西邻有山僧。各问其性情，变之俱不能。", "relation": "本条目"}])
    add_entry("n0144", "元结", "人物", "人物", "黄州", "唐",
              "唐代文学家；《漫问相里黄州》作者。",
              ("搜韵（人工资料）", "https://sou-yun.cn"), [], "黄州")

    # 会稽主题
    add_entry("n0401", "会稽刻石", "作品", "碑刻", "会稽", "秦",
              "秦李斯撰书四言诗；秦始皇三十七年（前210）巡会稽刻石；原石佚，存摹本/拓本。",
              ("搜韵（人工资料）", "https://sou-yun.cn"), [], "会稽",
              works=[{"title": "会稽刻石", "line": "皇帝休烈，平壹宇内，德惠攸长。卅有七年，亲巡天下，周览远方。", "relation": "本条目"}])
    add_entry("n0402", "会稽帖", "作品", "书法", "会稽", "北宋",
              "北宋章惇书；中国珍宝馆藏；释文、尺寸待补（人工资料，待核）。",
              ("中华珍宝馆（人工资料）", "https://g2.ltfc.net"),
              [media(local["image9.png"], "https://g2.ltfc.net")], "会稽")
    add_entry("n0403", "會稽郡故書雜集", "作品", "文献", "会稽", "民国",
              "民国四年（1915）周作人辑，三册，刻本；国家图书馆藏，索书号 FGFZ 地240.119 941（人工资料，待核）。",
              ("国家图书馆·中华古籍资源库（人工资料）", "https://guji.nlc.cn"), [], "会稽")
    add_entry("n0404", "赵之谦印", "作品", "篆刻", "会稽", "清",
              "清赵之谦刻“会稽赵之谦字撝叔印”；君匋艺术院藏（人工资料，待核）。",
              ("中华珍宝馆（人工资料）", "https://g2.ltfc.net"),
              [media(local["image10.png"], "https://g2.ltfc.net")], "会稽")
    add_entry("n0405", "李斯", "人物", "人物", "会稽", "秦",
              "秦代政治家、书法家；会稽刻石撰书者。",
              ("搜韵（人工资料）", "https://sou-yun.cn"), [], "会稽")
    add_entry("n0406", "章惇", "人物", "人物", "会稽", "北宋",
              "北宋政治家、书法家；《会稽帖》作者。",
              ("中华珍宝馆（人工资料）", "https://g2.ltfc.net"), [], "会稽")
    add_entry("n0407", "周作人", "人物", "人物", "会稽", "民国",
              "现代作家；辑《会稽郡故书杂集》。",
              ("国家图书馆·中华古籍资源库（人工资料）", "https://guji.nlc.cn"), [], "会稽")
    add_entry("n0408", "赵之谦", "人物", "人物", "会稽", "清",
              "清代书画家、篆刻家，会稽人；会稽赵之谦字撝叔印作者。",
              ("中华珍宝馆（人工资料）", "https://g2.ltfc.net"), [], "会稽")

    # ---------- 会稽主题 / 地点 ----------
    topic = next((t for t in topics if t.get("name") == "会稽"), None)
    if not topic:
        topic = {"name": "会稽", "aliases": ["會稽"], "summary": "秦会稽刻石、北宋会稽帖、会稽郡故书杂集、赵之谦印…",
                 "node_count": 0, "edge_count": 0, "lon": 120.58, "lat": 29.98, "modern": "浙江绍兴"}
        topics.append(topic)
    topic["lon"], topic["lat"], topic["modern"] = 120.58, 29.98, "浙江绍兴"
    place = next((p for p in places if p.get("name") == "会稽"), None)
    if not place:
        place = {"id": "place-huiji", "name": "会稽", "modern": "浙江绍兴",
                 "lon": 120.58, "lat": 29.98, "dynasty": "", "count": 0,
                 "topic_count": 0, "figures": ["李斯", "章惇", "周作人", "赵之谦"],
                 "topic": "会稽", "summary": "秦会稽刻石、会稽帖、会稽郡故书杂集等"}
        places.append(place)
    # add_entry 时会稽点还不存在，这里统一补挂
    for eid in ("n0401", "n0402", "n0403", "n0404", "n0405", "n0406", "n0407", "n0408"):
        e = by_id.get(eid)
        if e is not None and not e.get("places"):
            e["places"] = [{"name": "会稽", "lon": 120.58, "lat": 29.98,
                            "note": "人工资料挂靠", "modern": "浙江绍兴"}]

    # 新词条挂靠点计数：只给本次新增的词条加，重复运行不重复加
    new_ids = {eid for eid in ("n0030", "n0031", "n0143", "n0144",
                               "n0401", "n0402", "n0403", "n0404",
                               "n0405", "n0406", "n0407", "n0408")
               if eid not in existing_ids}
    for eid in new_ids:
        e = by_id.get(eid)
        if not e:
            continue
        for ep in e.get("places", []):
            p = next((x for x in places if x.get("name") == ep.get("name")), None)
            if p:
                p["count"] = int(p.get("count") or 0) + 1
                p["topic_count"] = int(p.get("topic_count") or 0) + 1
    # 会稽点按实际条目数重算（幂等）
    for p in places:
        if p.get("name") == "会稽":
            p["count"] = sum(1 for e in entries if any(x.get("name") == "会稽" for x in e.get("places", [])))
            p["topic_count"] = p["count"]

    # ---------- 关系 ----------
    def add_edge(src_id: str, tgt_id: str, rel: str, evidence: str = "人工资料（移动研讨课）") -> None:
        if src_id not in by_id or tgt_id not in by_id:
            return
        if any(r.get("source") == src_id and r.get("target") == tgt_id and r.get("relation") == rel for r in relations):
            return
        nums = [int(m.group(1)) for r in relations if (m := re.fullmatch(r"e(\d{4})", r.get("id", "")))]
        eid = f"e{(max(nums) + 1) if nums else 1:04d}"
        se, te = by_id[src_id], by_id[tgt_id]
        relations.append({
            "id": eid, "topic": te.get("topic") or se.get("topic") or "会稽",
            "source": src_id, "target": tgt_id, "source_name": se["name"], "target_name": te["name"],
            "relation": rel, "label": rel, "confidence": 0.5, "status": "待核对",
            "evidence": evidence, "evidence_count": 1,
        })
        se.setdefault("relations", []).append({"id": eid, "name": te["name"], "type": te["type"],
                                               "label": rel, "direction": "out"})
        te.setdefault("relations", []).append({"id": eid, "name": se["name"], "type": se["type"],
                                               "label": rel, "direction": "in"})

    add_edge("n0405", "n0401", "创作")
    add_edge("n0406", "n0402", "创作")
    add_edge("n0407", "n0403", "创作")
    add_edge("n0408", "n0404", "创作")
    add_edge("n0018", "n0031", "收藏")
    add_edge("n0144", "n0143", "创作")

    # ---------- 计数 / facets ----------
    for t in topics:
        t["node_count"] = sum(1 for e in entries if e.get("topic") == t["name"])
        t["edge_count"] = sum(1 for r in relations if r.get("topic") == t["name"])
    def uniq(vals):
        out = []
        for v in vals:
            v = (v or "").strip()
            if v and v not in out:
                out.append(v)
        return out
    facets = {
        "types": uniq(e.get("type") for e in entries),
        "subtypes": uniq(e.get("subtype") for e in entries),
        "dynasties": uniq(e.get("dynasty") for e in entries),
        "genres": uniq(e.get("genre") for e in entries),
        "sources": uniq(s.get("label") for e in entries for s in e.get("sources", [])),
        "topics": uniq(t.get("name") for t in topics),
    }

    save("entries", entries)
    save("places", places)
    save("relations", relations)
    save("topics", topics)
    save("facets", facets)
    print(f"entries={len(entries)} places={len(places)} relations={len(relations)} topics={len(topics)}")


if __name__ == "__main__":
    main()
