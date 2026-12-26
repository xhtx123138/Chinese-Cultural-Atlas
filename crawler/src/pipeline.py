# -*- coding: utf-8 -*-
"""采集流水线：搜索/取页 → 抽取 → 清洗 → 候选 → 规则置信度 →（可选）AI → 入库。"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
from pathlib import Path

import clean
import db
import extract as extract_mod
import fetch
import geocode
import llm
import score
from sources import get_source, normalize_url
import paths

MEDIA_DIR = paths.MEDIA_DIR
_GEO_CACHE: dict[str, dict | None] = {}


def _split_urls(text: str) -> list[str]:
    parts = re.split(r"[\s,，;；]+", text or "")
    out = []
    for p in parts:
        p = p.strip()
        if p:
            out.append(normalize_url(p))
    return out


# 自动搜索时把“主题”扩成更具体的古籍关键词；否则“兰亭”会搜到现代判决书。
TOPIC_QUERIES = {
    "兰亭": ["兰亭集序", "兰亭 王羲之", "兰亭"],
    "黄州": ["苏轼 黄州", "赤壁赋", "黄州"],
    "庐山": ["庐山 苏轼", "题西林壁", "庐山"],
    "会稽": ["会稽 兰亭", "会稽"],
}
BAD_TITLE = re.compile(
    r"判决书|裁定书|决定书|公告|通知|法院|检察院|公安局|人民政府|"
    r"有限公司|管理办法|条例|规定|行政复议|执行裁定|开庭"
)


def _title_relevant(title: str, topic: str, keyword: str) -> bool:
    t = clean.to_simplified(title or "")
    if not t or BAD_TITLE.search(t):
        return False
    terms = [x for x in (topic, keyword) if x]
    if not terms:
        return True
    return any(clean.to_simplified(x) in t for x in terms)


def search_wikisource(keyword: str, limit: int = 5, topic: str = "", strict: bool = True) -> list[str]:
    api = "https://zh.wikisource.org/w/api.php"
    q = urllib.parse.urlencode({
        "action": "query", "list": "search", "srsearch": keyword,
        "srlimit": max(1, min(50, max(limit * 4, 10))), "format": "json", "formatversion": 2,
    })
    r = fetch.http_get(api + "?" + q)
    data = json.loads(r["text"])
    titles = [x.get("title") for x in ((data.get("query") or {}).get("search") or [])]
    out = []
    for t in titles:
        if not t:
            continue
        if strict and topic and not _title_relevant(t, topic, keyword):
            continue
        u = "https://zh.wikisource.org/wiki/" + urllib.parse.quote((t or "").replace(" ", "_"))
        if u not in out:
            out.append(u)
        if len(out) >= limit:
            break
    return out


def search_souyun(keyword: str, limit: int = 5) -> list[str]:
    url = "https://sou-yun.cn/QueryPoem.aspx?key=" + urllib.parse.quote(keyword)
    r = fetch.http_get(url)
    hits = re.findall(r"""href=['"]/Query\.aspx\?type=poem1&id=(\d+)['"][^>]*>([^<]{1,40})</a>""", r["text"])
    out = []
    for pid, _title in hits[:max(1, min(20, limit))]:
        out.append(f"https://sou-yun.cn/Query.aspx?type=poem1&id={pid}")
    return out


def search_commons(keyword: str, limit: int = 5) -> list[str]:
    api = "https://commons.wikimedia.org/w/api.php"
    q = urllib.parse.urlencode({
        "action": "query", "list": "search", "srsearch": keyword,
        "srnamespace": 6, "srlimit": max(1, min(20, limit)),
        "format": "json", "formatversion": 2,
    })
    r = fetch.http_get(api + "?" + q)
    data = json.loads(r["text"])
    titles = [x.get("title") for x in ((data.get("query") or {}).get("search") or [])]
    return ["https://commons.wikimedia.org/wiki/" + urllib.parse.quote((t or "").replace(" ", "_"))
            for t in titles if t]


def _cross_source(quote: str, page_id: int) -> bool:
    q = (quote or "").strip()
    if len(q) < 12:
        return False
    with db.connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM candidates WHERE quote=? AND page_id<>?",
            (q, page_id),
        ).fetchone()
    return bool(row and row[0])


def _page_dict(page_id: int, url: str, site: str, title: str, author: str, dynasty: str,
               raw_text: str, cleaned_text: str, final_url: str, metadata: dict | None = None) -> dict:
    return {
        "id": page_id, "url": url, "site": site, "title": title, "author": author,
        "dynasty": dynasty, "raw_text": raw_text, "cleaned_text": cleaned_text,
        "final_url": final_url, "metadata": metadata or {},
    }


def _add_candidate(job: dict, page: dict, page_id: int, **kw) -> int | None:
    topic = job.get("topic") or ""
    src = get_source(job.get("source_id") or "custom")
    quote = (kw.get("quote") or "").strip()
    claim = kw.get("claim") or ""
    # 地名：地点节点优先用节点名，其余挂主题名。查不到记为 missing，人工可改。
    place_name = (kw.get("place_name") or "").strip()
    if not place_name:
        place_name = (kw.get("name") or "").strip() if kw.get("type") == "地点" else (topic or "").strip()
    if place_name not in _GEO_CACHE:
        _GEO_CACHE[place_name] = geocode.lookup(place_name) if place_name else None
    g = _GEO_CACHE.get(place_name) or {}
    geo_source = g.get("source", "")
    geo_status = "suggested" if g.get("lon") is not None else ("missing" if place_name else "")
    cross = _cross_source(quote, page_id) if quote else False
    image_ok = bool(kw.get("image_ok"))
    cand_for_score = {
        "source_url": kw.get("source_url") or page.get("final_url") or page.get("url"),
        "source_title": kw.get("source_title") or page.get("title"),
        "name": kw.get("name") or page.get("title"),
        "quote": quote,
        "author": kw.get("author") or page.get("author"),
        "dynasty": kw.get("dynasty") or page.get("dynasty"),
        "locator": kw.get("locator") or "",
    }
    rule, detail = score.rule_score(cand_for_score, page, cross_source=cross, image_ok=image_ok)
    ai = None
    ai_reason = ""
    if kw.get("use_ai") and llm.enabled() and quote:
        res = llm.analyze(quote, claim or f"{kw.get('name')}（{kw.get('type')}）", page.get("cleaned_text", "")[:1200])
        if res and "error" not in res:
            ai = res.get("confidence") if res.get("supports") else min(0.4, float(res.get("confidence") or 0))
            ai_reason = f"{'支持' if res.get('supports') else '不支持'}：{res.get('reason','')}"
    conf = score.combine(rule, ai)
    status = score.status_for(conf)
    data_status = "待核对"
    edited = {"rule": detail}
    if ai is not None:
        edited["ai"] = {"score": ai, "reason": ai_reason}
    cid = db.add_candidate(
        job_id=job["id"], page_id=page_id, topic=topic,
        kind=kw.get("kind", "evidence"), name=kw.get("name") or page.get("title") or "",
        type=kw.get("type") or "", subtype=kw.get("subtype") or "",
        dynasty=kw.get("dynasty") or page.get("dynasty") or "",
        author=kw.get("author") or page.get("author") or "",
        relation=kw.get("relation") or "", source_name=src["name"],
        source_title=kw.get("source_title") or page.get("title") or src["name"],
        source_url=kw.get("source_url") or page.get("final_url") or page.get("url") or "",
        locator=kw.get("locator") or "",
        place_name=place_name, place_lon=g.get("lon"), place_lat=g.get("lat"),
        geo_source=geo_source, geo_status=geo_status,
        quote=quote,
        quote_type=kw.get("quote_type") or "原文",
        subject=kw.get("subject") or "", object=kw.get("object") or "",
        confidence=conf, rule_score=rule, ai_score=ai, ai_reason=ai_reason,
        status=status, data_status=data_status,
        edited_json=edited,
    )
    if kw.get("kind") == "media":
        db.update_candidate(cid, status="auto_pass" if conf >= 0.60 else "needs_human")
    return cid


def _download_images(job: dict, page: dict, page_id: int, images: list[dict],
                     max_images: int = 6) -> int:
    n = 0
    for img in images[:max_images]:
        try:
            got = fetch.fetch_image(img["url"], MEDIA_DIR, page_url=page.get("final_url", ""))
            db.add_media(
                job_id=job["id"], candidate_id=None, page_id=page_id,
                url=img["url"], page_url=got.get("page_url", ""),
                local_path=got["local_path"], mime=got["mime"], bytes=got["bytes"],
                license="待确认", credit=img.get("alt", "")[:200],
                status="downloaded", hash=got["hash"],
            )
            n += 1
        except Exception as e:
            db.add_media(
                job_id=job["id"], candidate_id=None, page_id=page_id,
                url=img["url"], page_url=page.get("final_url", ""),
                local_path="", mime="", bytes=0, license="待确认", credit="",
                status="failed", hash="",
            )
            db.log_job(job["id"], f"图片失败：{img['url'][:80]}（{e}）")
    return n


def _build_candidates(job: dict, page: dict, page_id: int, keyword: str,
                      use_ai: bool, subject: str, relation: str, obj: str,
                      image_count: int) -> int:
    text = page.get("cleaned_text") or ""
    sents = clean.split_sentences(text)
    # 维基页面正文第一行常是标题本身；不要拿它当“原文引文”。
    page_title = clean.compact(page.get("title") or "")
    sents = [s for s in sents if clean.compact(s) != page_title]
    added = 0
    src = get_source(job.get("source_id") or "custom")
    topic = job.get("topic") or ""
    image_ok = image_count > 0

    # 1) 页面本身 → 一个 node 候选
    ptype = clean.guess_type(page.get("title", ""), text, page.get("metadata") or {})
    quote0 = sents[0] if sents else (page.get("metadata") or {}).get("名称", "")
    added += 1 if _add_candidate(
        job, page, page_id, kind="node", name=page.get("title") or keyword,
        type=ptype, subtype=ptype, relation="", quote=quote0,
        source_title=page.get("title") or src["name"],
        source_url=page.get("final_url") or page.get("url"),
        locator="页面正文", quote_type="原文" if quote0 else "著录",
        author=page.get("author", ""), dynasty=page.get("dynasty", ""),
        use_ai=use_ai, image_ok=image_ok,
        claim=f"页面《{page.get('title')}》的正文与元数据",
    ) else 0

    # 2) 含关键词/主体/页面标题的句子 → evidence 候选（最多 10 条）
    names = [x for x in (keyword, subject, obj, page.get("title")) if x]
    picked = []
    for s in sents:
        if len(picked) >= 10:
            break
        s_norm = clean.to_simplified(s)
        if any(n and (n in s or clean.to_simplified(n) in s_norm) for n in names) or (not names and len(s) >= 20):
            picked.append(s)
    if not picked:
        # 繁简/异体对不上时，退一步取前 8 条长句，至少让人有东西可看
        picked = [s for s in sents if len(s) >= 20][:8]
    for i, s in enumerate(picked, 1):
        rel = clean.guess_relation(s)
        added += 1 if _add_candidate(
            job, page, page_id, kind="evidence", name=(subject or page.get("title") or keyword),
            type=clean.guess_type(subject or page.get("title", ""), s, page.get("metadata") or {}),
            relation=rel, quote=s, source_title=page.get("title") or src["name"],
            source_url=page.get("final_url") or page.get("url"),
            locator=f"正文第 {i} 句", quote_type="原文",
            author=page.get("author", ""), dynasty=page.get("dynasty", ""),
            use_ai=use_ai, image_ok=image_ok,
            claim=f"{subject or page.get('title')} {rel} {obj or ''}".strip(),
        ) else 0

    # 3) 用户填了“主体-关系-客体” → 一个 edge 候选
    if subject and relation and obj:
        best = ""
        for s in sents:
            if subject in s or obj in s:
                best = s
                break
        if not best and sents:
            best = sents[0]
        added += 1 if _add_candidate(
            job, page, page_id, kind="edge", name=f"{subject} {relation} {obj}",
            type="", relation=relation, subject=subject, object=obj,
            quote=best, source_title=page.get("title") or src["name"],
            source_url=page.get("final_url") or page.get("url"),
            locator="关系句", quote_type="原文",
            author=page.get("author", ""), dynasty=page.get("dynasty", ""),
            use_ai=use_ai, image_ok=image_ok,
            claim=f"{subject} {relation} {obj}", 
        ) else 0

    return added


def run_job(job_id: str) -> None:
    job = db.get_job(job_id)
    if not job:
        return
    db.update_job(job_id, status="running", progress=1)
    inputs = job.get("inputs") or {}
    source_id = job.get("source_id") or inputs.get("source") or "custom"
    source = get_source(source_id)
    topic = (inputs.get("topic") or "").strip()
    keyword = (inputs.get("keyword") or topic or "").strip()
    raw_url = (inputs.get("url") or "").strip()
    limit = max(1, min(20, int(inputs.get("limit") or 3)))
    include_images = bool(inputs.get("include_images", True))
    use_ai = bool(inputs.get("use_ai", False))
    subject = (inputs.get("subject") or "").strip()
    relation = (inputs.get("relation") or "").strip()
    obj = (inputs.get("object") or "").strip()
    allow_local = bool(inputs.get("allow_local", False))

    try:
        urls = _split_urls(raw_url)
        if not urls:
            if not keyword:
                raise RuntimeError("没有可抓取的内容：请填主题/关键词，或切到“指定 URL”填链接")
            if source["kind"] == "auto":
                queries = []
                for q in ([keyword] if inputs.get("keyword") else []) + TOPIC_QUERIES.get(topic, []) + [keyword]:
                    if q and q not in queries:
                        queries.append(q)
                db.log_job(job_id, f"自动搜索「{topic or keyword}」：优先维基文库，图片用共享资源…")
                for q in queries:
                    try:
                        urls = search_wikisource(q, limit, topic=topic, strict=True)
                    except Exception as e:
                        db.log_job(job_id, f"  「{q}」搜索失败：{e}")
                        urls = []
                    if urls:
                        db.log_job(job_id, f"  用「{q}」搜到 {len(urls)} 条，已过滤判决书/公告等无关结果")
                        break
                if len(urls) < limit:
                    try:
                        more = search_commons(keyword, limit - len(urls))
                        urls += [u for u in more if u not in urls]
                    except Exception as e:
                        db.log_job(job_id, f"共享资源补图搜索失败（不影响正文）：{e}")
            elif source["kind"] == "wiki":
                db.log_job(job_id, f"在维基文库搜索「{keyword}」…")
                urls = search_wikisource(keyword, limit, topic=topic, strict=True)
            elif source["kind"] == "poem":
                db.log_job(job_id, f"在搜韵搜索「{keyword}」…")
                urls = search_souyun(keyword, limit)
            elif source["kind"] == "image":
                db.log_job(job_id, f"在维基共享资源搜索「{keyword}」…")
                urls = search_commons(keyword, limit)
            else:
                raise RuntimeError("这个来源不支持自动搜索；请换“自动/维基文库/搜韵/共享资源”，或切到“指定 URL”")
        urls = urls[:limit]
        if not urls:
            raise RuntimeError("没有搜到结果：换一个更短的关键词（如“兰亭”而不是整句），或切到“指定 URL”")

        total = len(urls)
        for idx, url in enumerate(urls, 1):
            db.update_job(job_id, progress=max(1, int(100 * (idx - 1) / max(1, total))))
            db.log_job(job_id, f"[{idx}/{total}] 抓取 {url}")
            try:
                r = fetch.http_get(url, allow_local=allow_local)
                html = r["text"]
                ex = extract_mod.extract(html, r["final_url"])
                cleaned = clean.clean_text(ex["raw_text"])
                if not cleaned:
                    raise RuntimeError("抽不到正文（可能是 JS 渲染/登录页）；请用手动粘贴")
                page_id = db.add_page(
                    job_id=job_id, url=url, final_url=r["final_url"], site=ex["site"],
                    title=ex["title"], author=ex["author"], dynasty=ex["dynasty"],
                    raw_html=html, raw_text=ex["raw_text"], cleaned_text=cleaned,
                    metadata=ex["metadata"], images=ex["images"], http_status=r["status"],
                    content_hash=ex["content_hash"],
                )
                image_count = 0
                if include_images and ex["images"]:
                    image_count = _download_images(job, ex, page_id, ex["images"])
                page = _page_dict(page_id, url, ex["site"], ex["title"], ex["author"],
                                  ex["dynasty"], ex["raw_text"], cleaned, r["final_url"],
                                  ex["metadata"])
                n = _build_candidates(job, page, page_id, keyword, use_ai,
                                      subject, relation, obj, image_count)
                db.log_job(job_id, f"  → 正文 {len(cleaned)} 字，候选 {n} 条，图片 {image_count} 张")
            except Exception as e:
                db.log_job(job_id, f"  [失败] {e}")
                # 失败也留一条 page，方便 UI 看到原因
                try:
                    db.add_page(job_id=job_id, url=url, final_url=url, site="", title="",
                                author="", dynasty="", raw_html="", raw_text="",
                                cleaned_text="", metadata={}, images=[], http_status=0,
                                content_hash="", error=str(e)[:500])
                except Exception:
                    pass
        db.update_job(job_id, status="done", progress=100, finished_at=db.now())
        db.log_job(job_id, "完成。")
    except Exception as e:
        db.update_job(job_id, status="error", error=str(e)[:800],
                      finished_at=db.now(), progress=100)
        db.log_job(job_id, f"任务失败：{e}")
