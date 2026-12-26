# -*- coding: utf-8 -*-
"""P1 评分器：confidence = S × E × I，分档、排队、写回。"""
import re, json
from collections import Counter
from .core import load, dump, validate

DELETE_URL = 0.4


def factor_S(x):
    u = (x.get("source_url") or "").strip()
    if not u:
        return 0.4, "无URL"
    if "/wiki/" in u or "Query.aspx" in u or re.search(r"/work/|/cultural/|/item/", u):
        return 1.0, "条目页"
    return 0.8, "主页/检索页"


VERIFY = {}


def factor_E(x, kind):
    if kind == "edge":
        ev = x.get("evidence_list") or []
        v = VERIFY.get(x.get("id"))
        if v:
            st = v.get("state")
            if st in ("exact", "cleaned", "fuzzy"):
                return 1.0, f"已回查({st})"
            if st == "wrong_page":
                return 0.4, "页面错"
            if st in ("failed", "no_deep_link"):
                return 0.5, "引文对不上/无深链接"
        if ev and any((q.get("quote") or "").strip() for q in ev):
            # 有引文但没跑过 verify：按文档是 0.6，不是 1.0。
            # 之前这里给 1.0，导致 16 条未回查的边被算成 0.95，虚高。
            return 0.6, f"引文{len(ev)}条(未回查)"
        if (x.get("evidence") or "").strip():
            return 0.6, "仅摘要"
        return 0.4, "无证据"
    t = x.get("source_title") or ""
    if not t:
        return 0.4, "无著录"
    if "检索" in t or "维基文库（" in t:
        return 0.6, "泛称著录"
    return 0.8, "具体书名" if "《" in t else "泛称著录"


def factor_I(x):
    if x.get("status") == "存疑":
        return 0.70, "存疑"
    txt = (x.get("note") or "") + (x.get("evidence") or "")
    if re.search(r"待核|待考|传称|异称|疑|争议|待补", txt):
        return 0.85, "含推断"
    return 1.0, "无推断"


def bucket_of(x, c, kind, s):
    line = 0.85 if kind == "edge" else 0.70
    if s == DELETE_URL:
        return "删除"
    if c >= line:
        return "免审"
    if c >= 0.50:
        return "待审"
    if c >= 0.35:
        return "高风险"
    return "高风险" if x.get("status") == "存疑" else "删除"


def run(data_path, outdir="out", verify_path=""):
    global VERIFY
    if verify_path:
        try:
            VERIFY = load(verify_path)
            print(f"载入回查结果 {len(VERIFY)} 条")
        except FileNotFoundError:
            print("警告：verify 文件不存在，按未回查处理")
    d = load(data_path)
    rows = []
    for kind, arr in (("node", d.get("nodes") or []), ("edge", d.get("edges") or [])):
        for x in arr:
            s, rs = factor_S(x)
            e, re_ = factor_E(x, kind)
            i, ri = factor_I(x)
            # 主题锚点（节点名 == 主题名）是这张图的根，不参与「删除」判定
            anchor = (kind == "node" and (x.get("name") or "") == (x.get("topic") or ""))
            c = round(round(min(0.95, s * e * i) / 0.05) * 0.05, 2)
            if anchor:
                c = max(c, 0.5)
            old = x.get("confidence", 0.5)
            x["confidence"] = c
            rows.append(dict(kind=kind, id=x["id"], topic=x.get("topic"),
                             name=x.get("name") or f'{x.get("source")}->{x.get("target")}',
                             old=old, new=c,
                             bucket=("待审" if anchor and bucket_of(x, c, kind, s) == "删除"
                                     else bucket_of(x, c, kind, s)),
                             S=rs, E=re_, I=ri, status=x.get("status")))
    dump(d, f"{outdir}/data-scored.json")

    cnt = Counter(r["bucket"] for r in rows)
    order = {"删除": 0, "高风险": 1, "待审": 2, "免审": 3}
    rows.sort(key=lambda r: (order[r["bucket"]], r["new"]))
    lines = ["# 人工审核队列", "",
             "| # | 档 | 分数 | 旧分 | 类型 | 条目 | S | E | I | 状态 |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for n, r in enumerate(rows, 1):
        lines.append(f"| {n} | {r['bucket']} | **{r['new']:.2f}** | {r['old']:.2f} | "
                     f"{'边' if r['kind']=='edge' else '节点'} | {r['id']} {r['name']} | "
                     f"{r['S']} | {r['E']} | {r['I']} | {r['status']} |")
    open(f"{outdir}/review-queue.md", "w", encoding="utf-8").write("\n".join(lines))

    total = len(rows)
    print(f"总 {total} 条")
    for b in ("免审", "待审", "高风险", "删除"):
        print(f"  {b}: {cnt[b]} ({cnt[b]/total:.0%})")
    print(f"写出 {outdir}/data-scored.json、{outdir}/review-queue.md")
    return cnt
