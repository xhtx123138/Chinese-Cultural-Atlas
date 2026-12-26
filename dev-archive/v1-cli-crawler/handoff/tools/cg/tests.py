# -*- coding: utf-8 -*-
"""离线自测：不联网，验证解析器和校验器。

跑法：python run.py selftest
"""
import json, os, tempfile
from .verify import norm, NOTE
from .quotes import content_lines, souyun_body
from .quality import acceptable, has_personal_info
from .core import validate
from . import score as score_mod
from .score import factor_E

FAILED = []


def check(name, cond, detail=""):
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        FAILED.append(name)


def t_souyun_body():
    page = ("诗词 黄仲通 惠州野吏亭 首页 查询 韵典 课堂 登录 关于 客服 粤ICP备17077571号\n"
            "惠州野吏亭 北宋 · 黄仲通 五言律诗 押青韵\n"
            "野吏厌看花，亭空无主家。落日照荒草，秋风生白沙。\n"
            "（○宋诗纪事卷二十七。）。\n"
            "粤ICP备17077571号 关于本站 联系我们")
    b = souyun_body(page, "惠州野吏亭")
    check("搜韵：切掉导航", "关于本站" not in b and "粤ICP" not in b)
    check("搜韵：保留正文", "野吏厌看花" in b)
    check("搜韵：去掉空白", " " not in b and "\n" not in b)
    check("搜韵：标题只留一处", b.count("惠州野吏亭") <= 2, b[:40])


def t_content_lines():
    txt = "首页 查询 韵典 课堂 登录 关于 客服\n" \
          "孤山寺北贾亭西，水面初平云脚低。\n" \
          "几处早莺争暖树，谁家新燕啄春泥。\n" \
          "姊妹计划 百科 大典 数据项"
    c = content_lines(txt)
    check("切句：保留诗句", any("孤山寺北" in x for x in c), str(c)[:80])
    check("切句：滤掉导航", not any("韵典" in x for x in c))
    check("切句：条数上限", len(c) <= 6, len(c))


def t_norm():
    check("归一化：去标点", norm("孤山寺北，賈亭西。") == "孤山寺北賈亭西")
    check("归一化：去夹注", "一作" not in norm("朝曦迎客豔一作「艷」重岡"))
    check("归一化：保留正文", "朝曦迎客" in norm("朝曦迎客豔一作「艷」重岡"))


def t_quality():
    ok1, s1, _ = acceptable("岳陽樓記", "岳陽樓記 作者： 范仲淹 北宋 慶曆四年春，滕子京謫守巴陵郡")
    ok2, s2, _ = acceptable("岳阳市机动车停车条例", "本条例自2023年施行 第一条 为了加强管理")
    ok3, s3, _ = acceptable("某某判决书", "本院认为 原告与被告 审判员 张三 二〇二三年")
    check("闸门：古籍收", ok1, s1)
    check("闸门：法规弃", not ok2, s2)
    check("闸门：判决书弃", not ok3, s3)
    check("个人信息：识别身份证", has_personal_info("身份证号 440101199001011234"))
    check("个人信息：正常文不误判", not has_personal_info("慶曆四年春，滕子京謫守巴陵郡"))


def t_validate():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "data", "data-tiers.json")
    if not os.path.exists(p):
        print("  - 跳过 validate（找不到 data/data-tiers.json）")
        return
    d = json.load(open(p, encoding="utf-8-sig"))
    errs, warns = validate(d)
    check("校验：样例数据 0 错误", not errs, str(errs[:2]))


def t_fetch_apply():
    from .core import load, dump
    from .fetch import apply
    d = {"topics": [{"name": "T"}],
         "nodes": [{"id": "n00001", "topic": "T", "name": "寒食帖", "type": "书法作品",
                    "dynasty": "北宋", "source_url": "", "source_title": "",
                    "status": "待核对", "confidence": 0.5, "note": ""}],
         "edges": []}
    c = {"candidates": [{"node_id": "n00001", "url": "https://example.org/x",
                         "fields": {"名称": "寒食帖", "年代": "北宋", "尺寸": "34.2cm"}}],
         "failed": []}
    td = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "_selftest")
    os.makedirs(td, exist_ok=True)
    if True:
        dp, cp = os.path.join(td, "d.json"), os.path.join(td, "c.json")
        dump(d, dp); dump(c, cp)
        apply(cp, dp)
        n = load(dp)["nodes"][0]
        check("回填：补 source_url", n["source_url"] == "https://example.org/x", n["source_url"])
        check("回填：补 source_title", "寒食帖" in n["source_title"], n["source_title"])
        check("回填：note 带年代尺寸", "北宋" in n["note"] and "34.2cm" in n["note"], n["note"])
        check("回填：置信度上升", n["confidence"] > 0.5, n["confidence"])


def t_fetch_empty_targets():
    """回归：空 targets 不能崩，也不能把 dict 当成 list 遍历。"""
    from .fetch import run
    td = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "_selftest")
    os.makedirs(td, exist_ok=True)
    p = os.path.join(td, "empty-targets.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"targets": []}, f)
    cands, fails = run(p, td)
    check("fetch：空 targets 返回 0 条", cands == [] and fails == [], f"{cands} {fails}")


def t_score_unverified():
    """回归：有引文但没回查，E 必须是 0.6，不能是 1.0。"""
    score_mod.VERIFY = {}
    e = {"id": "e1", "evidence_list": [{"quote": "测试引文"}], "status": "待核对"}
    v, why = factor_E(e, "edge")
    check("评分：未回查引文=0.6", v == 0.6, f"{v} {why}")
    score_mod.VERIFY = {"e2": {"state": "exact"}}
    e2 = {"id": "e2", "evidence_list": [{"quote": "测试引文"}], "status": "待核对"}
    v2, why2 = factor_E(e2, "edge")
    check("评分：已回查引文=1.0", v2 == 1.0, f"{v2} {why2}")
    score_mod.VERIFY = {}


def t_review_relation():
    from .core import load, dump
    from .review import run
    d = {"topics": [{"name": "T"}],
         "nodes": [{"id": "n00001", "topic": "T", "name": "A", "type": "人物", "dynasty": "唐",
                    "source_url": "u", "source_title": "t", "status": "待核对", "confidence": 0.5, "note": ""},
                   {"id": "n00002", "topic": "T", "name": "B", "type": "文献", "dynasty": "唐",
                    "source_url": "u", "source_title": "t", "status": "待核对", "confidence": 0.5, "note": ""}],
         "edges": [{"id": "e00001", "topic": "T", "source": "n00001", "target": "n00002",
                    "relation": "创作", "evidence": "原依据", "source_url": "u",
                    "status": "待核对", "confidence": 0.5}]}
    rv = {"e00001": {"state": "已核对", "relation": "题跋", "evidence_note": "复核改判"}}
    td = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "_selftest")
    os.makedirs(td, exist_ok=True)
    if True:
        dp, rp = os.path.join(td, "d2.json"), os.path.join(td, "r.json")
        dump(d, dp); dump(rv, rp)
        run(dp, rp, dp)
        e = load(dp)["edges"][0]
        check("复核：能改关系", e["relation"] == "题跋", e["relation"])
        check("复核：能补依据", "复核改判" in e["evidence"], e["evidence"])
        check("复核：状态变已核对", e["status"] == "已核对", e["status"])


def t_consistency():
    from .core import load, dump
    from .consistency import run as crun
    d = {"topics": [{"name": "T"}], "nodes": [
        {"id": "n00001", "topic": "T", "name": "苏轼", "type": "人物", "dynasty": "北宋",
         "source_url": "u1", "source_title": "《甲》", "status": "待核对", "confidence": 0.8, "note": ""},
        {"id": "n00002", "topic": "T", "name": "苏轼", "type": "人物", "dynasty": "南宋",
         "source_url": "", "source_title": "", "status": "待核对", "confidence": 0.4, "note": ""}],
        "edges": []}
    td = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "_selftest")
    os.makedirs(td, exist_ok=True)
    dp = os.path.join(td, "cons.json")
    dump(d, dp)
    rows = crun(dp, apply=True, md=os.path.join(td, "cons.md"))
    check("一致性：抓到朝代冲突", any(r[3] for r in rows), str(rows))
    n2 = [n for n in load(dp)["nodes"] if n["id"] == "n00002"][0]
    check("一致性：补空出处", n2["source_url"] == "u1", n2["source_url"])
    check("一致性：不硬改朝代", n2["dynasty"] == "南宋", n2["dynasty"])


def run():
    print("离线自测（不联网）")
    for fn in (t_souyun_body, t_content_lines, t_norm, t_quality, t_validate,
               t_fetch_apply, t_fetch_empty_targets, t_score_unverified,
               t_review_relation, t_consistency):
        print(f"\n[{fn.__name__}]")
        fn()
    print()
    if FAILED:
        print(f"{len(FAILED)} 项失败：{', '.join(FAILED)}")
        return False
    print("全部通过")
    return True
