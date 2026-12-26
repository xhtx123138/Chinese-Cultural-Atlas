# -*- coding: utf-8 -*-
"""复核队列：把"规则判不了"的记录挑出来，给人工/LLM 审。

分级：
  A 必审 —— 引文对不上 / 页面错 / 支撑弱 / 关系判不出 / 从没回查过
  B 待补 —— 完全没有引文、节点无源；可以晚点补，不阻塞

规则能判定的（引文 exact + 支撑充分）不进队列。
"""
import re, json
from .core import load, dump, STATUS

REL_KW = {
    "创作": r"作|撰|書|书|赋|賦|诗|詩|词|詞",
    "临摹": r"摹|临|臨|拓|刻本|石本",
    "记载": r"载|載|記|记|录|錄|著录|著錄|志",
    "交游": r"游|遊|会|會|宴|集",
    "收藏": r"藏|内府|內府|钤|鈐|购|購",
    "题跋": r"跋|题|題",
}
TIME = re.compile(r"永和|元豐|元丰|慶曆|庆历|紹聖|绍圣|熙寧|熙宁|嘉祐|貞觀|贞观|"
                  r"乾隆|康熙|至正|[0-9]{2,4}\s*年")


def weak_support(sentence, a, b, rel):
    """句子和这条边有没有连接：名字 / 关系词 / 时间地名，三样全无 = 弱。"""
    s = re.sub(r"\s+", "", sentence or "")
    sc = 0
    for nm in (a, b):
        core = re.sub(r"（.*?）|\(.*?\)", "", nm or "")
        if len(core) >= 2 and core in s:
            sc += 2
    if re.search(REL_KW.get(rel, r"$^"), s):
        sc += 2
    if TIME.search(s) or any(x in s for x in (a or "", b or "") if len(x or "") >= 2):
        sc += 1
    return sc == 0, sc


def run(data_path, verify_path="", out="out/review-queue.json"):
    d = load(data_path)
    nodes = {n["id"]: n for n in d.get("nodes") or []}
    verify = {}
    if verify_path:
        try:
            verify = load(verify_path)
        except FileNotFoundError:
            print("警告：verify 文件不存在，所有引文都算未回查")

    items = []
    for e in d.get("edges") or []:
        a = (nodes.get(e.get("source")) or {}).get("name", "")
        b = (nodes.get(e.get("target")) or {}).get("name", "")
        evs = e.get("evidence_list") or []
        base = {"kind": "edge", "id": e["id"], "topic": e.get("topic"),
                "from": a, "relation": e.get("relation"), "to": b,
                "sentence": (evs[0].get("quote") if evs else ""),
                "source_url": (evs[0].get("source_url") if evs else e.get("source_url", "")),
                "confidence": e.get("confidence")}

        if not evs:
            items.append(dict(base, level="B", reason="no_quote",
                              hint="只有摘要，还没有可回查的原文"))
            continue

        v = verify.get(e["id"])
        if not v:
            items.append(dict(base, level="A", reason="never_verified",
                              hint="有引文但没跑过回查"))
            continue
        if v.get("state") in ("failed", "wrong_page"):
            items.append(dict(base, level="A", reason=f"verify_{v['state']}",
                              hint="引文在源页里找不到，或页面不对"))
            continue

        # 创作/记载是「作品↔人/地」的事实，出处页本身就证明了它；
        # 引文只是作品正文，不该要求它复述作者名或地名。
        if e.get("relation") in ("创作", "记载") and v.get("state") in ("exact", "cleaned", "fuzzy"):
            continue
        weak, sc = weak_support(evs[0].get("quote", ""), a, b, e.get("relation"))
        if weak:
            items.append(dict(base, level="A", reason="weak_support", score=sc,
                              hint="句子是真的，但推不出这个关系"))
        # 支撑充分 → 不进队列

    for n in d.get("nodes") or []:
        if not (n.get("source_url") or "").strip():
            items.append({"kind": "node", "id": n["id"], "topic": n.get("topic"),
                          "from": n.get("name"), "relation": "", "to": "",
                          "sentence": n.get("note", ""), "source_url": "",
                          "confidence": n.get("confidence"),
                          "level": "B", "reason": "no_source",
                          "hint": "节点没有任何来源"})

    order = {"A": 0, "B": 1}
    items.sort(key=lambda x: (order[x["level"]], x["topic"] or "", x["id"]))
    cnt = {"A": sum(1 for x in items if x["level"] == "A"),
           "B": sum(1 for x in items if x["level"] == "B")}
    dump({"generated": "auto", "counts": cnt, "total": len(items), "items": items}, out)
    print(f"队列 {len(items)} 条：A 必审 {cnt['A']}，B 待补 {cnt['B']} → {out}")
    for it in items[:6]:
        print(f"  [{it['level']}] {it['id']} {it['topic']} {it['reason']} — {it['hint']}")
    return items
