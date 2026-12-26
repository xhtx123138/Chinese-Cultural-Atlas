# -*- coding: utf-8 -*-
"""统计报告：每主题规模、状态、引文覆盖率、置信度分档、图片覆盖。"""
import json, os, re
from collections import Counter, defaultdict
from .core import load
from .score import factor_S, factor_E, factor_I, bucket_of


def run(data_path, media_path="", out="out/report.md"):
    d = load(data_path)
    nodes = {n["id"]: n for n in d.get("nodes") or []}
    edges = d.get("edges") or []
    media = {}
    if media_path and os.path.exists(media_path):
        m = load(media_path)
        media = {x["node_id"]: x for x in (m.get("items") or m.get("places") or [])}

    per = defaultdict(lambda: {"n": 0, "e": 0, "q": 0, "st": Counter(), "bk": Counter()})
    for n in nodes.values():
        p = per[n["topic"]]
        p["n"] += 1
        p["st"][n.get("status")] += 1
        # 与 score.py 用同一个 S×E×I 公式，避免两个报告对不上。
        s = factor_S(n)[0]
        c = round(round(min(0.95, s * factor_E(n, "node")[0] * factor_I(n)[0]) / 0.05) * 0.05, 2)
        p["bk"][bucket_of(n, c, "node", s)] += 1
    for e in edges:
        p = per[e["topic"]]
        p["e"] += 1
        p["st"][e.get("status")] += 1
        s = factor_S(e)[0]
        c = round(round(min(0.95, s * factor_E(e, "edge")[0] * factor_I(e)[0]) / 0.05) * 0.05, 2)
        p["bk"][bucket_of(e, c, "edge", s)] += 1
        if e.get("evidence_list"):
            p["q"] += 1

    L = ["# 数据报告", "",
         "| 主题 | 节点 | 边 | 记录 | 有引文的边 | 引文覆盖率 | 待核对 | 存疑 | 免审 | 高风险 |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    tn = te = tq = 0
    for name, p in per.items():
        tn += p["n"]; te += p["e"]; tq += p["q"]
        cov = f"{p['q']/p['e']:.0%}" if p["e"] else "-"
        L.append(f"| {name} | {p['n']} | {p['e']} | {p['n']+p['e']} | {p['q']} | {cov} | "
                 f"{p['st'].get('待核对',0)} | {p['st'].get('存疑',0)} | "
                 f"{p['bk'].get('免审',0)} | {p['bk'].get('高风险',0)} |")
    L.append(f"| **合计** | **{tn}** | **{te}** | **{tn+te}** | **{tq}** | "
             f"**{tq/te:.0%}** | | | | |")

    # 图片覆盖
    if media:
        L += ["", "## 图片覆盖", "",
              "| access | 数量 |", "|---|---|"]
        for k, v in Counter(x.get("access") or "未标" for x in media.values()).items():
            L.append(f"| {k} | {v} |")
        L += ["", "> `file` 本地有图；`link` 外链；`login` 需登录；"
                  "`unreachable` 网络不可达；`none_rank` 等级低未配；`none_obj` 无实物。"]

    # 缺引文清单
    miss = [e for e in edges if not e.get("evidence_list")]
    if miss:
        L += ["", f"## 缺引文的边（{len(miss)} 条，按置信度升序）", "",
              "| 边 | 关系 | 依据（摘要） | 置信度 |", "|---|---|---|---|"]
        for e in sorted(miss, key=lambda x: x.get("confidence", 0)):
            L.append(f"| {e['id']} | {e.get('relation')} | {(e.get('evidence') or '')[:40]} | "
                     f"{e.get('confidence', 0):.2f} |")

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L[:8]))
    print(f"\n写出 {out}")
    return per
