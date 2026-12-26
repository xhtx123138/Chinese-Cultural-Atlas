# -*- coding: utf-8 -*-
"""审核状态流转：把 review.json 套回 data.json。

review.json（人/界面写）：
  {"e1101": {"state":"已核对","reviewer":"张三","at":"2026-10-20 15:12","note":"原文核对无误"},
   "e1102": {"state":"存疑","reviewer":"李四","at":"...","note":"引文来自说明行"}}

为什么单独存：data.json 的边只有 10 个字段，放不下 reviewer 和审核时间；
而且全量 import 会把已核对降级，用这个文件可以重新套回去。
"""
import json
from .core import load, dump, STATUS, RELS


def run(data_path, review_path, out=""):
    d = load(data_path)
    rv = load(review_path)
    if not isinstance(rv, dict):
        raise SystemExit("review.json 必须是 {id: {...}} 形式")

    idx = {x["id"]: x for x in (d.get("nodes") or []) + (d.get("edges") or [])}
    unknown, changed, skipped = [], 0, 0

    for rid, r in rv.items():
        st = r.get("state")
        if st not in STATUS:
            raise SystemExit(f"{rid} 的 state 不在枚举内：{st}")
        x = idx.get(rid)
        if not x:
            unknown.append(rid)
            continue
        # 关系可以改：判错了就在复核时改掉
        if r.get("relation") and rid.startswith("e"):
            nr = r["relation"]
            if nr not in RELS:
                raise SystemExit(f"{rid} 的 relation 不在枚举内：{nr}")
            if nr != x.get("relation"):
                dup = [e for e in (d.get("edges") or [])
                       if e["id"] != rid and e["source"] == x["source"]
                       and e["target"] == x["target"] and e["relation"] == nr]
                if dup:
                    print(f"  [跳过] {rid} 改成「{nr}」会和 {dup[0]['id']} 重复")
                else:
                    print(f"  [改关系] {rid} {x['relation']} → {nr}")
                    x["relation"] = nr
                    changed += 1
        # 复核时可以补一句依据
        if r.get("evidence_note"):
            old = x.get("evidence") or ""
            add = r["evidence_note"].strip()
            if add and add not in old:
                x["evidence"] = (old + "；" + add) if old else add
                changed += 1
        if x.get("status") == st:
            skipped += 1
            continue
        x["status"] = st
        changed += 1
        if st == "已核对" and not (x.get("evidence_list") or x.get("evidence")):
            print(f"  [警告] {rid} 标已核对，但没有引文也没有摘要")

    if unknown:
        print(f"  [忽略] {len(unknown)} 个 id 在数据里不存在：{', '.join(unknown[:5])}")
    target = out or data_path
    dump(d, target)
    print(f"套用审核结果：变更 {changed}，未变 {skipped}，忽略 {len(unknown)} → {target}")
    return changed
