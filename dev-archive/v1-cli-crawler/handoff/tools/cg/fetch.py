# -*- coding: utf-8 -*-
"""P2 抓取器：按 targets.json 里给的条目页，抓元数据 / 著录文字，产出候选。

不猜 URL、不做站内搜索——珍宝馆没有公开搜索接口，硬猜只会拿到 404。
所以输入必须是"已经知道的条目页"。URL 从哪来：人工在浏览器里搜到，粘进 targets.json。

用法：
  python run.py fetch --targets data/fetch-targets.json --out out
"""
import json, os, re
from .core import http_get, strip_html, dump, load
from .score import factor_S, factor_E, factor_I

FIELDS = ["年代", "材质", "尺寸", "功能", "作者", "质地", "形式", "收藏", "钤印"]


def parse_ltfc(text):
    """珍宝馆条目页：标题 + 若干 label/value 行。"""
    out = {}
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if lines:
        out["名称"] = lines[0][:40]
    for i, l in enumerate(lines[:-1]):
        if l in FIELDS:
            v = lines[i + 1]
            if v and v not in FIELDS:
                out[l] = v[:60]
    return out


def parse_generic(text):
    """故宫等：从正文里找「标签：值」或「标签 换行 值」。"""
    out = {}
    for f in FIELDS:
        m = re.search(f + r"\s*[：:]\s*([^\n]{1,60})", text)
        if m:
            out[f] = m.group(1).strip()
    if not out:
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        for i, l in enumerate(lines[:-1]):
            if l in FIELDS and lines[i + 1] not in FIELDS:
                out[l] = lines[i + 1][:60]
    return out


def run(targets_path, outdir="out"):
    tg = json.load(open(targets_path, encoding="utf-8"))
    # 注意：空列表也是合法输入，不能用 `or tg`，否则 [] 会变成整个 dict，
    # 遍历时拿到字符串 "targets"，随后 it.get(...) 直接 AttributeError。
    items = tg.get("targets") if isinstance(tg, dict) and "targets" in tg else tg
    if not isinstance(items, list):
        raise SystemExit("targets 文件必须是 {\"targets\": [...]} 或一个数组")
    raw_dir = os.path.join(outdir, "raw")
    os.makedirs(raw_dir, exist_ok=True)
    cands, fails = [], []
    print(f"目标 {len(items)} 条")
    for it in items:
        url, nid, kind = it.get("url"), it.get("node_id"), it.get("kind", "node")
        if not url or not nid:
            fails.append({"node_id": nid, "reason": "缺 url 或 node_id"})
            continue
        try:
            body = http_get(url, cache_dir=raw_dir)
        except Exception as e:
            print(f"  [失败] {nid} {url} —— {e}")
            fails.append({"node_id": nid, "url": url, "reason": str(e)})
            continue
        text = strip_html(body)
        fields = parse_ltfc(text) if "ltfc" in url else parse_generic(text)
        if not fields:
            print(f"  [空] {nid} 没解析出字段")
            fails.append({"node_id": nid, "url": url, "reason": "解析为空"})
            continue
        cands.append({"node_id": nid, "kind": kind, "url": url,
                      "fields": fields, "raw_chars": len(text)})
        print(f"  [ok] {nid} {fields}")

    dump({"generated_targets": len(items), "candidates": cands, "failed": fails},
         f"{outdir}/fetch-candidates.json")
    print(f"\n成功 {len(cands)} / 失败 {len(fails)}；写出 {outdir}/fetch-candidates.json")
    return cands, fails


def apply(cand_path, data_path, out=""):
    """把 fetch 抓到的候选回填进 data：补 source_url / source_title / note，重算置信度。"""
    d = load(data_path)
    c = load(cand_path)
    nodes = {n["id"]: n for n in d.get("nodes") or []}
    changed = filled = 0
    skipped = []
    for item in c.get("candidates") or []:
        nid = item.get("node_id")
        n = nodes.get(nid)
        if not n:
            skipped.append((nid, "节点不存在"))
            continue
        f = item.get("fields") or {}
        nm = f.get("名称") or n.get("name") or ""
        touched = False
        if not (n.get("source_url") or "").strip() and item.get("url"):
            n["source_url"] = item["url"]
            touched = True
        if not (n.get("source_title") or "").strip() and nm:
            n["source_title"] = f"《{nm}》"
            touched = True
        bits = [f"{k}：{v}" for k, v in f.items()
                if k in ("年代", "材质", "尺寸", "收藏", "作者", "功能") and v]
        if bits:
            old = n.get("note") or ""
            add = "；".join(b for b in bits if b not in old)
            if add:
                n["note"] = (old + "；" + add) if old else add
                touched = True
        if touched:
            sv, _ = factor_S(n)
            ev, _ = factor_E(n, "node")
            iv, _ = factor_I(n)
            n["confidence"] = round(round(min(0.95, sv * ev * iv) / 0.05) * 0.05, 2)
            filled += 1
        changed += 1
    for nid, why in skipped:
        print(f"  [跳过] {nid} —— {why}")
    target = out or data_path
    dump(d, target)
    print(f"回填 {filled}/{changed} 个节点 → {target}")
    return filled
