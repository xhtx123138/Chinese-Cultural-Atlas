# -*- coding: utf-8 -*-
"""反查：从地名倒推节点。

输入一个地名 → 搜维基文库/搜韵 → 得到"提到它的作品" → 抽出作者 → 组成
  地点 + 文献（作品）+ 人物（作者）
  边：作者 —创作→ 作品；作品 —记载→ 地点
全部标 origin=reverse、confidence=0.5，靠后面的 batch/verify/queue 筛。

用法：
  python run.py reverse --places 惠州,儋州 --out out/reverse.json
"""
import re, urllib.parse
from .core import load, dump, http_get, strip_html, RELS
from .quotes import souyun_search, souyun_text, page_text, search_title
from .quality import acceptable, has_personal_info

AUTHOR = re.compile(r"诗词\s+([\u4e00-\u9fff·]{2,6})\s")
BAD_TITLE = re.compile(r"判决|判決|裁定|有限公司|分公司|法院|民初|合同|纠纷|糾紛|起诉|"
                       r"条例|條例|批复|批復|规定|規定|办法|辦法|通知|决定|決定|公告|"
                       r"决议|決議|政府|管理|规划|規劃|方案|意见|意見|统计|統計|章程")


def ws_search_raw(place, limit=24):
    # 必须加负向过滤，否则全是裁判文书
    srch = f'{place} -判决 -裁定 -有限公司 -法院 -纠纷'
    q = "https://zh.wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "list": "search", "srsearch": srch,
         "srlimit": limit, "format": "json", "formatversion": 2})
    try:
        import json
        j = json.loads(http_get(q, cache_dir="out/raw"))
        return [h["title"] for h in ((j.get("query") or {}).get("search") or [])]
    except Exception:
        return []


def ws_section0(title):
    """取页面首段，用来读「作者：X 朝代」和确认地名确实出现在正文里。"""
    q = "https://zh.wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "parse", "page": title, "prop": "text", "section": 0,
         "format": "json", "formatversion": 2, "redirects": 1})
    try:
        import json
        j = json.loads(http_get(q, cache_dir="out/raw"))
        if "error" in j:
            return ""
        return strip_html(j["parse"]["text"])
    except Exception:
        return ""


def ws_works(place, limit=6):
    """维基文库反查：命中页必须真的出现地名，且能读到作者才收。"""
    out = []
    kept = []
    for title in ws_search_raw(place, limit * 4):
        # 丢通卷页（…/卷07、…/第1332卷），留别集和专名页（…/惠州府部）
        if re.search(r"/(卷\d|第\d+卷)", title):
            continue
        if title in kept:
            continue
        kept.append(title)
    for title in kept:
        if BAD_TITLE.search(title) or title == place:
            continue
        t = ws_section0(title)
        if not t or place not in t:
            continue
        ok, sc, why = acceptable(title, t)
        if not ok or has_personal_info(t):
            continue
        m = re.search(r"作者[：:]\s*([\u4e00-\u9fff·]{2,6})", t)
        out.append((title, m.group(1) if m else ""))
        if len(out) >= limit:
            break
    return out


def sy_works(place, limit=8):
    """搜韵按地名搜，返回 [(作品名, 作者, url)]。"""
    out = []
    for pid, title in souyun_search(place, limit=limit + 4):
        if BAD_TITLE.search(title):
            continue
        try:
            txt, url = souyun_text(pid)
        except Exception:
            continue
        ok, sc, why = acceptable(title, txt)
        if not ok or has_personal_info(txt):
            continue
        m = AUTHOR.search(txt[:2000])
        if not m:
            m2 = re.search(r"[\u4e00-\u9fff]{1,2}\s*·\s*([\u4e00-\u9fff]{2,4})", txt[:2000])
            author = m2.group(1) if m2 else ""
        else:
            author = m.group(1)
        out.append((title, author, url))
        if len(out) >= limit:
            break
    return out


def build(place, sy_limit=6, ws_limit=4, start_n=30000, start_e=30000):
    nodes, edges = [], []
    nid, eid = start_n, start_e
    name2id = {}

    def add_node(name, typ, dyn="不详", url="", title=""):
        nonlocal nid
        if name in name2id:
            return name2id[name]
        nid += 1
        i = f"n{nid:05d}"
        name2id[name] = i
        nodes.append({"id": i, "topic": place, "name": name, "type": typ,
                      "dynasty": dyn, "source_url": url, "source_title": title,
                      "status": "待核对", "confidence": 0.5,
                      "note": "反查生成，待查证"})
        return i

    def add_edge(a, rel, b, ev, url=""):
        nonlocal eid
        if a not in name2id or b not in name2id:
            return
        eid += 1
        edges.append({"id": f"e{eid:05d}", "topic": place,
                      "source": name2id[a], "target": name2id[b], "relation": rel,
                      "evidence": ev, "source_url": url,
                      "status": "待核对", "confidence": 0.5})

    add_node(place, "地点")

    # 搜韵：作品 + 作者（sy_limit<=0 时跳过）
    for title, author, url in (sy_works(place, sy_limit) if sy_limit > 0 else []):
        add_node(title, "文献", url=url, title=title)
        add_edge(title, "记载", place, f"《{title}》提到{place}", url)
        if author:
            # 人物也要带出处，否则会被判成「无来源」而划进删除
            add_node(author, "人物", url=url, title=f"《{title}》")
            add_edge(author, "创作", title, f"{author}作《{title}》", url)

    # 维基文库：作品 + 作者（首段里读「作者：X」）
    for title, author in ws_works(place, ws_limit):
        if title in name2id:
            continue
        url = "https://zh.wikisource.org/wiki/" + urllib.parse.quote(title)
        add_node(title, "文献", url=url, title=f"《{title}》")
        add_edge(title, "记载", place, f"《{title}》提到{place}", url)
        if author:
            # 人物也要带出处，否则会被判成「无来源」而划进删除
            add_node(author, "人物", url=url, title=f"《{title}》")
            add_edge(author, "创作", title, f"{author}作《{title}》", url)

    return {"topics": [{"name": place, "aliases": [], "summary": f"反查生成：{place}"}],
            "nodes": nodes, "edges": edges}


def run(places, out="out/reverse.json", sy_limit=6, ws_limit=4):
    all_data = {"topics": [], "nodes": [], "edges": []}
    for p in places:
        d = build(p, sy_limit, ws_limit,
                  start_n=30000 + len(all_data["nodes"]),
                  start_e=30000 + len(all_data["edges"]))
        all_data["topics"] += d["topics"]
        all_data["nodes"] += d["nodes"]
        all_data["edges"] += d["edges"]
        print(f"  {p}：{len(d['nodes'])} 节点 / {len(d['edges'])} 边")
    dump(all_data, out)
    print(f"\n合计 {len(all_data['topics'])} 个地名，"
          f"{len(all_data['nodes'])} 节点 / {len(all_data['edges'])} 边 → {out}")
    print("下一步：batch 补引文 → verify → queue")
    return all_data
