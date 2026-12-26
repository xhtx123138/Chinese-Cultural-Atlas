# -*- coding: utf-8 -*-
"""规则置信度：先由写死的规则给分，再决定“机器通过”还是“必须人工”。

评分只看可验证的东西，不看文笔：
  来源深度 0.25 + 引文命中 0.35 + 元数据完整 0.15 + 交叉来源 0.15 + 图片 0.10
"""
from __future__ import annotations

from urllib.parse import urlparse

from clean import quote_in_page

WEIGHTS = {"source": 0.25, "quote": 0.35, "meta": 0.15, "cross": 0.15, "image": 0.10}
AUTO_PASS = 0.60      # 低于 auto_pass 必须人工；>=auto_pass 机器通过但仍标“待核对”
HIGH = 0.85           # 建议优先抽检


def configure(auto_pass: float | None = None, high: float | None = None) -> None:
    """设置页可调阈值；high 必须 >= auto_pass。"""
    global AUTO_PASS, HIGH
    try:
        if auto_pass is not None:
            AUTO_PASS = max(0.0, min(1.0, float(auto_pass)))
        if high is not None:
            HIGH = max(0.0, min(1.0, float(high)))
        if HIGH < AUTO_PASS:
            HIGH = AUTO_PASS
    except Exception:
        pass


def source_depth(url: str) -> tuple[float, str]:
    p = urlparse(url or "")
    path = (p.path or "").strip("/")
    if not path:
        return 0.30, "库主页"
    if "/wiki/" in (p.path or "") or "/work/" in (p.path or "") or "/item/" in (p.path or ""):
        return 1.00, "条目页"
    if len(path.split("/")) >= 2:
        return 0.80, "较深路径"
    return 0.60, "浅路径"


def meta_score(cand: dict, page: dict | None = None) -> tuple[float, str]:
    page = page or {}
    has_title = bool((cand.get("source_title") or "").strip() or (cand.get("name") or "").strip())
    has_author = bool((cand.get("author") or page.get("author") or "").strip())
    has_dynasty = bool((cand.get("dynasty") or page.get("dynasty") or "").strip())
    has_locator = bool((cand.get("locator") or "").strip())
    n = sum([has_title, has_author, has_dynasty, has_locator])
    return min(1.0, n / 3.0), f"元数据 {n}/4"


def rule_score(cand: dict, page: dict, cross_source: bool = False,
               image_ok: bool = False) -> tuple[float, dict]:
    s_src, s_src_why = source_depth(cand.get("source_url") or page.get("final_url") or page.get("url"))
    page_text = (page.get("cleaned_text") or "") + "\n" + (page.get("raw_text") or "")
    q_state = quote_in_page(cand.get("quote") or "", page_text)
    s_quote = {"exact": 1.0, "cleaned": 0.85, "fuzzy": 0.55, "none": 0.0}[q_state]
    s_meta, s_meta_why = meta_score(cand, page)
    s_cross = 1.0 if cross_source else 0.0
    s_img = 1.0 if image_ok else 0.0

    total = (WEIGHTS["source"] * s_src + WEIGHTS["quote"] * s_quote +
             WEIGHTS["meta"] * s_meta + WEIGHTS["cross"] * s_cross +
             WEIGHTS["image"] * s_img)
    detail = {
        "source": round(s_src, 2), "source_why": s_src_why,
        "quote": round(s_quote, 2), "quote_state": q_state,
        "meta": round(s_meta, 2), "meta_why": s_meta_why,
        "cross": round(s_cross, 2), "image": round(s_img, 2),
        "total": round(min(1.0, total), 3),
    }
    return round(min(1.0, total), 3), detail


def combine(rule: float, ai: float | None) -> float:
    if ai is None:
        return round(rule, 3)
    return round(0.70 * rule + 0.30 * max(0.0, min(1.0, ai)), 3)


def status_for(confidence: float) -> str:
    return "auto_pass" if confidence >= AUTO_PASS else "needs_human"


def label(confidence: float) -> str:
    if confidence >= HIGH:
        return "高置信（建议抽检）"
    if confidence >= AUTO_PASS:
        return "机器通过（待人工抽检）"
    return "必须人工"
