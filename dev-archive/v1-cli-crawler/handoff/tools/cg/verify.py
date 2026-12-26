# -*- coding: utf-8 -*-
"""引文回查：四种错法里，机器能验的三种。

① 夹注污染：剥掉「一作…」，剥完能匹配就接受清洗后的版本
② 页面错：消歧义 / 标题不符 / 非作品页 → 拒收
③ 复述行当原文：命中 又稱/現藏/作者： 等 → 建议改 quote_type=著录

输出 out/verify.json（旁路，不改 data.json 的契约）：
  {"e1101": {"state":"exact","page_ok":true,"quote_used":"...","suggest":"原文"}}
state: exact / cleaned / fuzzy / failed / wrong_page
"""
import json, re, urllib.parse
from difflib import SequenceMatcher
from .core import load, dump, http_get, strip_html

API = "https://zh.wikisource.org/w/api.php"
DISAMBIG = re.compile(r"消歧[义義]|可以指|這是一個消歧")
NONWORK = re.compile(r"^分类[:：]|^分類[:：]|索引頁|索引页|目錄頁|目录页")
META = re.compile(r"又稱|又名|又稱作|現藏|现藏|並稱|并称|作者[：:]|朝代[：:]|尺寸|"
                  r"卷首|鈐|钤|引首|題跋|题跋")
PUNCT = re.compile(r"[\s\u3000，。；：、！？,.;:!?…—\-–·「」『』〈〉《》〈〉〔〕（）()\[\]\"'“”‘’]")
NOTE = re.compile(r"一作\s*[「『（(][^」』）)]{1,10}[」』）)]"
                r"|一作\s*[\u4e00-\u9fff]{1,4}(?=[\s，。；、])"
                r"|（[^）]{0,8}）|\([^)]{0,8}\)")


def norm(s):
    s = NOTE.sub("", s or "")
    s = PUNCT.sub("", s)
    return s


def split_sents(text, lo=5, hi=200):
    out = []
    for raw in re.split(r"[。！？；\n]", text or ""):
        s = raw.strip()
        if lo <= len(s) <= hi:
            out.append(s)
    return out


def fetch_page(url):
    m = re.search(r"zh\.wikisource\.org/wiki/([^?#]+)", url or "")
    if m:
        title = urllib.parse.unquote(m.group(1))
        q = API + "?" + urllib.parse.urlencode(
            {"action": "parse", "page": title, "prop": "text",
             "redirects": 1, "format": "json", "formatversion": 2})
        j = json.loads(http_get(q))
        if "error" in j:
            return None, title
        return strip_html(j["parse"]["text"]), title
    try:
        return strip_html(http_get(url)), ""
    except Exception:
        return None, ""


def check_one(ev, page_norm, sents_raw, sents_norm):
    q = (ev.get("quote") or "").strip()
    if not q:
        return "failed", ""
    nq = norm(q)
    if not nq:
        return "failed", ""
    # 带夹注：优先返回页面上那句干净的
    if NOTE.search(q):
        for raw, sn in zip(sents_raw, sents_norm):
            if nq and nq in sn:
                return "cleaned", re.sub(r"\s+", "", NOTE.sub("", raw))
    if nq in page_norm:
        return "exact", q
    for s in sents_norm:
        if nq in s or s in nq:
            return "cleaned", s
    best, best_s = 0.0, ""
    for s in sents_norm:
        r = SequenceMatcher(None, nq, s).ratio()
        if r > best:
            best, best_s = r, s
    if best >= 0.90:
        return "fuzzy", best_s
    return "failed", ""


def run(data_path, outdir="out", apply=False):
    d = load(data_path)
    nodes = {n["id"]: n for n in d.get("nodes") or []}
    result, stat = {}, {"exact": 0, "cleaned": 0, "fuzzy": 0, "failed": 0,
                        "wrong_page": 0, "no_deep_link": 0}
    cache = {}

    for e in d.get("edges") or []:
        evs = e.get("evidence_list") or []
        if not evs:
            continue
        url = (evs[0].get("source_url") or e.get("source_url") or "").strip()
        # 只有库主页、没有具体页面 → 不是引文错，是出处没写深链接
        if re.fullmatch(r"https?://[^/]+/?", url):
            result[e["id"]] = {"state": "no_deep_link", "page_ok": False,
                                "reason": "出处只写了库主页，无法回查"}
            stat["no_deep_link"] = stat.get("no_deep_link", 0) + 1
            print(f"  {e['id']:6s} no_deep_link")
            continue
        if url not in cache:
            page, title = fetch_page(url)
            if page is None:
                cache[url] = (None, title)
            else:
                # 页面级判断
                bad = DISAMBIG.search(page) or NONWORK.search(page.strip()[:200])
                cache[url] = (page, title, bool(bad))
        got = cache[url]
        if got[0] is None:
            result[e["id"]] = {"state": "failed", "page_ok": False, "reason": "页面打不开"}
            stat["failed"] += 1
            continue
        page, title, bad = got
        if bad:
            result[e["id"]] = {"state": "wrong_page", "page_ok": False,
                               "reason": "消歧义/非作品页", "title": title}
            stat["wrong_page"] += 1
            continue

        page_norm = norm(page)
        sents_raw = split_sents(page)
        sents_norm = [norm(s) for s in sents_raw]
        st, used = check_one(evs[0], page_norm, sents_raw, sents_norm)
        suggest = "著录" if META.search(evs[0].get("quote") or "") else "原文"
        result[e["id"]] = {"state": st, "page_ok": True, "quote_used": used,
                           "suggest": suggest, "title": title}
        stat[st] = stat.get(st, 0) + 1
        print(f"  {e['id']:6s} {st:10s} {'(建议改著录)' if suggest == '著录' else ''}")

    if apply:
        fixed = 0
        for e in d.get("edges") or []:
            r = result.get(e["id"])
            evs = e.get("evidence_list") or []
            if not r or not evs:
                continue
            if r["state"] == "cleaned" and r.get("quote_used"):
                evs[0]["quote"] = r["quote_used"]
                fixed += 1
            if r.get("suggest") == "著录":
                evs[0]["quote_type"] = "著录"
        dump(d, data_path)
        print(f"已回写 {data_path}：清洗 {fixed} 条")
    dump(result, f"{outdir}/verify.json")
    ok = stat["exact"] + stat["cleaned"] + stat["fuzzy"]
    total = ok + stat["failed"] + stat["wrong_page"] + stat.get("no_deep_link", 0)
    print(f"\n共 {total} 条有引文的边")
    print(f"  通过 {ok}（exact {stat['exact']} / cleaned {stat['cleaned']} / fuzzy {stat['fuzzy']}）")
    print(f"  失败 {stat['failed']}，页面错 {stat['wrong_page']}，无深链接 {stat.get('no_deep_link', 0)}")
    print(f"真实引文率：{ok/total:.0%}" if total else "没有可验的边")
    print(f"写出 {outdir}/verify.json")
    return result, stat
