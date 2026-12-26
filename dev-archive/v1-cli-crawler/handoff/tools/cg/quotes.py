# -*- coding: utf-8 -*-
"""引文补全：给只有摘要的边，从维基文库原文页里取句子，人工挑一句写回。

不猜语义：维基文库的作品页通常正文在前、模板与版权声明在后，
所以只做三件事——去样板行、按句切、按出现顺序给前几条，人来认。

用法：
  python run.py quotes --data data/data.json --topic 黄州
  python run.py quotes --data data/data.json --only e0106 --pick 1 --apply
"""
import json, re, urllib.parse
from html import unescape
from .core import load, dump, http_get, strip_html
from .score import factor_S, factor_E, factor_I
from .verify import NOTE, META, NONWORK

API = "https://zh.wikisource.org/w/api.php"
BOILER = re.compile(r"公有领域|公有領域|版权|版權|维基|維基|分类|分類|编辑|編輯|"
                    r"本作品|此作品|取自|隐私|隱私|免责|免責|下载|下載|"
                    r"姊妹计划|姊妹計劃|数据项|數據項|添加链接|新增連結|作者：|作者:|"
                    r"粤ICP|公网安备|客服|联系我们|关于本站|詩詞|诗词  \|"
                    r"判决|判決|裁定|原告|被告|公民身份号码|公民身份號碼|身份证|身份證|"
                    r"律师|律師|有限公司|年出生|住址|汉族|漢族|法释|法釋")


def wiki_api(params):
    url = API + "?" + urllib.parse.urlencode(dict(params, format="json", formatversion=2))
    return json.loads(http_get(url))




def canonical_title(title):
    """简繁/重定向：让 MediaWiki 把标题转成实际存在的那一个。"""
    q = API + "?" + urllib.parse.urlencode({
        "action": "query", "titles": title, "converttitles": 1,
        "redirects": 1, "format": "json", "formatversion": 2})
    try:
        j = json.loads(http_get(q, cache_dir="out/raw"))
        for pg in (j.get("query") or {}).get("pages") or []:
            if not pg.get("missing"):
                return pg.get("title") or title
    except Exception:
        pass
    return None


def page_text(title, variant=""):
    params = {"action": "parse", "page": title, "prop": "text", "redirects": 1}
    if variant:
        params["variant"] = variant
    j = wiki_api(params)
    if "error" in j:
        # 简繁/异体对不上：让 MediaWiki 转一次标题再试
        alt = canonical_title(title)
        if alt and alt != title:
            j = wiki_api({"action": "parse", "page": alt, "prop": "text", "redirects": 1,
                          **(({"variant": variant}) if variant else {})})
            if "error" not in j:
                return strip_html(j["parse"]["text"])
        return None
    return strip_html(j["parse"]["text"])


def search_title(q):
    j = wiki_api({"action": "query", "list": "search", "srsearch": q, "srlimit": 3})
    hits = ((j.get("query") or {}).get("search") or [])
    return hits[0]["title"] if hits else None


def content_lines(text, limit=6):
    """去样板 → 按句号/分号/换行切 → 只留 6~120 字的行，按原顺序取前几条。"""
    out = []
    for raw in re.split(r"[。！？；\n]", text):
        s = NOTE.sub("", raw).strip()
        if not (6 <= len(s) <= 120):
            continue
        if BOILER.search(s) or DISAMBIG.search(s):
            continue
        if not re.search(r"[\u4e00-\u9fff]", s):
            continue
        out.append(s)
        if len(out) >= limit:
            break
    return out


DISAMBIG = re.compile(r"消歧[义義]|可以指|這是一個")
MODERN = re.compile(r"判决|判決|裁定|原告|被告|人民法院|公民身份号码|公民身份號碼|"
                    r"身份证|身份證|律师|律師|有限公司|年出生|法释|法釋")


def resolve(edge, nodes):
    u = edge.get("source_url") or ""
    m = re.search(r"zh\.wikisource\.org/wiki/([^?#]+)", u)
    if m:
        return urllib.parse.unquote(m.group(1)), "source_url"
    src = nodes.get(edge.get("source")) or {}
    tgt = nodes.get(edge.get("target")) or {}
    # 创作/记载：原文在源节点；临摹/收藏/题跋：对象在目标节点
    if edge.get("relation") in ("创作", "记载"):
        seq = (src.get("name"), tgt.get("name"), src.get("source_title"), tgt.get("source_title"))
    else:
        seq = (tgt.get("name"), src.get("name"), tgt.get("source_title"), src.get("source_title"))
    for cand in seq:
        if not cand:
            continue
        # 只认文献/书法作品这类有原文的节点
        owner = None
        for nm in (src, tgt):
            if nm.get("name") == cand and nm.get("type") not in ("文献", "书法作品"):
                owner = nm
        if owner:
            continue
        title = re.sub(r"^《|》$", "", cand)
        if not title:
            continue
        pt = page_text(title)
        if pt is not None:
            if DISAMBIG.search(pt):
                # 消歧义页：试「标题 (人物)」
                for who in (src.get("name"), tgt.get("name")):
                    if not who:
                        continue
                    alt = f"{title} ({who})"
                    p2 = page_text(alt)
                    if p2 and not DISAMBIG.search(p2) and not MODERN.search(p2):
                        return alt, "消歧义→" + who
                return None, "消歧义页"
            if not MODERN.search(pt):
                return title, "按名直达"
        hit = search_title(title)
        # 检索命中必须标题对得上，否则宁可不补
        if hit and (title in hit or hit in title):
            return hit, "检索命中"
    return None, "无页面"


def try_disambig(title, edge, nodes, author=""):
    """消歧义页：依次试「标题 (人物名)」「标题 (书名)」，取第一个存在且不歧义的。"""
    names = []
    for k in ("source", "target"):
        n = nodes.get(edge.get(k)) or {}
        for v in (n.get("name"), n.get("source_title")):
            if v:
                names.append(re.sub(r"^《|》$", "", v))
    if author:
        names.append(author)
    for who in names:
        alt = f"{title} ({who})"
        try:
            t = page_text(alt)
        except Exception:
            continue
        if t and not DISAMBIG.search(t) and not MODERN.search(t):
            return alt
    return None


try_disambig_placeholder = None


# ---------------- 第二个源：搜韵 ----------------
SY = "https://sou-yun.cn"
SY_NAV = re.compile(r"首页|查询|韵典|课堂|其它|登录|关于|客服|粤ICP|诗社|书店|简繁|"
                    r"校验|对仗|典故|地图|阅读|综合|古籍检索|类书|诗词库|分类诗词|"
                    r"作品不分行|下一页|上一页|共\d+，分\d+页")


def souyun_search(q, limit=5):
    """在搜韵按标题搜，返回 [(id, title)]。"""
    url = f"{SY}/QueryPoem.aspx?key={urllib.parse.quote(q)}"
    html = http_get(url, cache_dir="out/raw")
    hits = re.findall(r"""href=['"]/Query\.aspx\?type=poem1&id=(\d+)['"][^>]*>([^<]{1,40})</a>""", html)
    out, seen = [], set()
    for pid, title in hits:
        t = unescape(title).strip()
        if pid in seen or not t:
            continue
        seen.add(pid)
        out.append((pid, t))
        if len(out) >= limit:
            break
    return out


def souyun_text(pid):
    url = f"{SY}/Query.aspx?type=poem1&id={pid}"
    txt = strip_html(http_get(url, cache_dir="out/raw"))
    return txt, url




def souyun_body(txt, title):
    """搜韵页面：扁平化去空白，标题出现两次，第二次之后是正文。

    去空白顺便解决搜韵正文里到处插空格的问题（"朝曦迎客 豔  重岡"）。
    """
    if not txt:
        return ""
    flat = re.sub(r"\s+", "", txt)
    t = re.sub(r"\s+", "", title or "")
    if not t:
        return flat[:1500]
    i = flat.find(t)
    if i < 0:
        return flat[:1500]
    j = flat.find(t, i + len(t))
    body = flat[j:] if j >= 0 else flat[i + len(t):]
    body = re.split(r"（○|○《|粤ICP|关于本站|联系我们|上一首|下一首", body)[0]
    return body[:1500]


def try_souyun(edge, nodes, wanted, author=""):
    """维基文库找不到时，去搜韵按标题找一遍；标题必须对得上。"""
    for w in wanted:
        if not w:
            continue
        core = re.sub(r"^《|》$", "", w)
        try:
            hits = souyun_search(core, limit=10)
        except Exception:
            continue
        pat = re.compile(r"^" + re.escape(core) + r"\s*([（(][^）)]*[）)]|其一|其二|二首|三首|四首)?$")
        for pid, title in hits:
            if not pat.match(title.strip()):
                continue
            try:
                txt, url = souyun_text(pid)
            except Exception:
                continue
            if txt and not DISAMBIG.search(txt) and not MODERN.search(txt):
                if author and author not in txt[:400]:
                    continue
                return souyun_body(txt, title), url, title
    return None, None, ""


# ---------------- 主流程 ----------------

def author_of(e, nodes, edges):
    for n in (nodes.get(e.get("source")) or {}, nodes.get(e.get("target")) or {}):
        if n.get("type") == "人物":
            return n.get("name") or ""
    work = e.get("source") if e.get("relation") in ("记载", "题跋") else e.get("target")
    for e2 in edges:
        if e2.get("relation") == "创作" and e2.get("target") == work:
            return (nodes.get(e2.get("source")) or {}).get("name") or ""
    return ""


def run(data_path, outdir="out", only="", topic="", dry_run=True, pick=0, apply=False, page=""):
    d = load(data_path)
    nodes = {n["id"]: n for n in d.get("nodes") or []}
    todo = [e for e in d.get("edges") or [] if not e.get("evidence_list")]
    if topic:
        todo = [e for e in todo if e.get("topic") == topic]
    if only:
        todo = [e for e in todo if e["id"] == only]

    print(f"待补引文的边 {len(todo)} 条" + ("（预览，不写回）" if dry_run else ""))
    ok = no_page = no_match = 0

    for e in todo:
        st = nodes.get(e.get("source")) or {}
        tt = nodes.get(e.get("target")) or {}
        # 人物—人物、地点—人物这类边，维基文库上没有一句话能直接支撑，跳过
        if st.get("type") not in ("文献",) and tt.get("type") not in ("文献",):
            no_page += 1
            print(f"  [跳过] {e['id']} {e.get('relation')} —— 两端都不是文献，无原文可引")
            continue
        page_url = ""
        title, how = (page, "人工指定") if page else resolve(e, nodes)
        if title:
            page_url = "https://zh.wikisource.org/wiki/" + urllib.parse.quote(title)
            try:
                text = page_text(title)
            except Exception as ex:
                no_page += 1
                print(f"  [失败] {e['id']} 取页出错：{ex}")
                continue
        else:
            # 维基文库没有 → 换第二个源：搜韵
            wanted = [n.get("name") for n in (tt, st) if n.get("type") == "文献"]
            text, page_url, sy_title = try_souyun(e, nodes, wanted, author_of(e, nodes, d.get("edges") or []))
            if not text:
                no_page += 1
                print(f"  [跳过] {e['id']} {e.get('relation')} —— 维基文库、搜韵都没有")
                continue
            title, how = sy_title, "搜韵"
            print(f"  [搜韵] {e['id']} 命中《{sy_title}》")
        if text and DISAMBIG.search(text):
            author = ""
            work_id = e.get("source") if e.get("relation") in ("记载", "题跋") else e.get("target")
            for e2 in d.get("edges") or []:
                if e2.get("relation") == "创作" and e2.get("target") == work_id:
                    author = (nodes.get(e2.get("source")) or {}).get("name") or ""
                    break
            alt = try_disambig(title, e, nodes, author)
            if alt:
                t2 = page_text(alt)
                if t2 and not DISAMBIG.search(t2) and not MODERN.search(t2):
                    print(f"  [跳转] {e['id']} 《{title}》→《{alt}》")
                    title, text, how = alt, t2, "消歧义跳转"
                else:
                    no_match += 1
                    print(f"  [拒收] {e['id']} 《{title}》是消歧义页，跳转失败")
                    continue
            else:
                no_match += 1
                print(f"  [拒收] {e['id']} 《{title}》是消歧义页")
                continue
        if text and NONWORK.search(text.strip()[:200]):
            no_match += 1
            print(f"  [拒收] {e['id']} 《{title}》是分类/索引页")
            continue
        if text and MODERN.search(text):
            no_match += 1
            print(f"  [拒收] {e['id']} 《{title}》是现代文本")
            continue
        cands = content_lines(text or "")
        if not cands:
            # 页面在、但切不出句子 → 再试一次搜韵
            wanted = [n.get("name") for n in (tt, st) if n.get("type") == "文献"]
            txt, sy_url, sy_title = try_souyun(e, nodes, wanted, author_of(e, nodes, d.get("edges") or []))
            cands2 = content_lines(txt or "")
            if cands2:
                cands, title, how, page_url = cands2, sy_title, "搜韵", sy_url
                print(f"  [搜韵] {e['id']} 命中《{sy_title}》")
        if not cands:
            no_match += 1
            print(f"  [无内容] {e['id']} 《{title}》没切出可用句子")
            continue
        ok += 1
        print(f"\n  === {e['id']} {e.get('relation')}  《{title}》（{how}）")
        for k, s in enumerate(cands, 1):
            print(f"    [{k}] {s}")
        if apply and pick and 1 <= pick <= len(cands):
            s = cands[pick - 1]
            e["evidence_list"] = [{
                "quote": s,
                "source_title": f"《{title}》",
                "source_url": page_url or "https://zh.wikisource.org/wiki/" + urllib.parse.quote(title),
                "locator": f"原文页第 {pick} 条候选（人工已确认）",
                "quote_type": "著录" if META.search(s) else "原文",
            }]
            sv, _ = factor_S(e)
            ev, _ = factor_E(e, "edge")
            iv, _ = factor_I(e)
            e["confidence"] = round(round(min(0.95, sv * ev * iv) / 0.05) * 0.05, 2)
            print(f"    -> 已写入，confidence={e['confidence']:.2f}")

    if apply and not dry_run:
        dump(d, data_path)
        print(f"\n已写回 {data_path}")
    else:
        dump(d, f"{outdir}/data-quotes-preview.json")
    print(f"\n结果：可补 {ok}，无页面 {no_page}，页内无可用句 {no_match}")
    return ok, no_page, no_match
