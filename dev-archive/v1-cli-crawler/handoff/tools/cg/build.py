# -*- coding: utf-8 -*-
"""P3 构建器：合并多个数据片段，查冲突；支持增量（重跑不炸）。

增量规则（--incremental）：
  节点 id 已存在 → 保留旧的，只把空的 source_url/source_title/note 补上
  边 (起点,终点,关系) 已存在 → 跳过
  新节点/新边 → 追加
"""
from .core import load, dump, validate


def merge(files, incremental=False):
    topics, nodes, edges = [], [], []
    seen_topic = set()
    node_by_id, edge_by_key = {}, {}
    filled = added = skipped = 0

    for fi, f in enumerate(files):
        first = (fi == 0)
        d = load(f)
        for t in d.get("topics") or []:
            n = (t.get("name") or "").strip()
            if n and n not in seen_topic:
                seen_topic.add(n)
                topics.append(t)

        for n in d.get("nodes") or []:
            old = node_by_id.get(n["id"])
            if old is not None:
                if not incremental:
                    raise SystemExit(f"[冲突] 节点 id 重复：{n['id']}（{f}）")
                for k in ("source_url", "source_title", "note"):
                    if not (old.get(k) or "").strip() and (n.get(k) or "").strip():
                        old[k] = n[k]
                        filled += 1
                if not first:
                    skipped += 1
                continue
            node_by_id[n["id"]] = n
            nodes.append(n)
            if not first:
                added += 1

        for e in d.get("edges") or []:
            k = (e.get("source"), e.get("target"), e.get("relation"))
            if k in edge_by_key:
                if not incremental:
                    raise SystemExit(f"[冲突] 重复边：{k}（{e['id']} in {f}）")
                old = edge_by_key[k]
                if not (old.get("evidence_list") or []) and (e.get("evidence_list") or []):
                    old["evidence_list"] = e["evidence_list"]
                    filled += 1
                skipped += 1
                continue
            edge_by_key[k] = e
            edges.append(e)
            if not first:
                added += 1

    return {"topics": topics, "nodes": nodes, "edges": edges}, dict(
        added=added, skipped=skipped, filled=filled)


def run(inputs, out, incremental=False):
    data, st = merge(inputs, incremental)
    errors, warns = validate(data)
    for w in warns:
        print("警告:", w)
    for e in errors:
        print("错误:", e)
    if errors:
        raise SystemExit(f"\n不通过：{len(errors)} 条错误，未写出。")
    dump(data, out)
    n, e = len(data["nodes"]), len(data["edges"])
    print(f"合并 {len(inputs)} 个文件 → {out}" + ("（增量）" if incremental else ""))
    print(f"新增 {st['added']}，跳过重复 {st['skipped']}，补空字段 {st['filled']}")
    print(f"主题 {len(data['topics'])} 个 · 节点 {n} · 边 {e} · 记录 {n+e}")
    print("通过：0 条错误")
    return data
