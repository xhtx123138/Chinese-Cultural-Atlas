# -*- coding: utf-8 -*-
"""跨主题一致性：同一个人物/地点在多个主题里各有一条节点，容易写岔。

检查：按 (名称, 类型) 分组，比 dynasty / source_url / source_title。
  --apply：用「信息最全的那条」补空字段，并统一朝代

不改 id（id 是引用锚点，不能动），只补字段。
"""
from collections import defaultdict
from .core import load, dump
from .score import factor_S, factor_E, factor_I

FILL = ("dynasty", "source_url", "source_title")
CHECK = ("dynasty",)   # 只有朝代算真冲突；出处不同是正常的（各主题引不同作品）


def group(d):
    g = defaultdict(list)
    for n in d.get("nodes") or []:
        g[(n.get("name"), n.get("type"))].append(n)
    return {k: v for k, v in g.items() if len(v) > 1}


def conflicts(nodes):
    out = []
    for f in CHECK:
        vals = {(n.get(f) or "").strip() for n in nodes}
        vals.discard("")
        if len(vals) > 1:
            out.append((f, sorted(vals)))
    return out


def run(data_path, apply=False, md="out/consistency.md"):
    d = load(data_path)
    g = group(d)
    rows, fixed = [], 0

    for (name, typ), nodes in sorted(g.items(), key=lambda x: -len(x[1])):
        conf = conflicts(nodes)
        rows.append((name, typ, len(nodes), conf))
        if apply and conf:
            # 信息最全的那条当基准
            best = max(nodes, key=lambda n: sum(1 for f in FILL if (n.get(f) or "").strip()))
            for n in nodes:
                if n is best:
                    continue
                touched = False
                for f in FILL:
                    if not (n.get(f) or "").strip() and (best.get(f) or "").strip():
                        n[f] = best[f]
                        touched = True
                if touched:
                    sv, _ = factor_S(n)
                    ev, _ = factor_E(n, "node")
                    iv, _ = factor_I(n)
                    n["confidence"] = round(round(min(0.95, sv * ev * iv) / 0.05) * 0.05, 2)
                    fixed += 1

    L = ["# 跨主题一致性", "",
         f"重复节点组 {len(rows)} 个；有字段冲突的 "
         f"{sum(1 for r in rows if r[3])} 个。", ""]
    if rows:
        L += ["| 名称 | 类型 | 出现次数 | 冲突 |", "|---|---|---|---|"]
        for name, typ, cnt, conf in rows:
            desc = "、".join(f"{f}={ '/'.join(v) }" for f, v in conf) or "—"
            L.append(f"| {name} | {typ} | {cnt} | {desc} |")
        L += ["", "> 同一条数据在多个主题里各有一条节点是**允许的**（主题是切片）。",
              "> 抽查的是**朝代**：同一实体朝代不一致才是真矛盾；",
              "> 出处不同是正常的（每个主题引的是不同作品）。"]
    open(md, "w", encoding="utf-8").write("\n".join(L))

    if apply:
        dump(d, data_path)
        print(f"统一了 {fixed} 条节点的空字段 → {data_path}")
    print(f"重复节点组 {len(rows)} 个，冲突 {sum(1 for r in rows if r[3])} 个 → {md}")
    for name, typ, cnt, conf in rows[:8]:
        if conf:
            print(f"  {name}（{typ}）×{cnt}：" + "、".join(f"{f}={v}" for f, v in conf))
    return rows
