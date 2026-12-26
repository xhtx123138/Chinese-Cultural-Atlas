# -*- coding: utf-8 -*-
"""质量闸门：不靠穷举黑名单，靠"正例特征 − 负例特征"打分。

黑名单永远漏，所以反过来做：页面要有"古籍的样子"才收。
  正例：朝代名、作者行、书名号、文言虚词
  负例：判决书/法规/公司/个人信息
"""
import re

POS_DYN = re.compile(r"先秦|秦|汉|漢|魏晋|魏晉|南北朝|隋|唐|五代|宋|辽|遼|金|元|明|清|民国|民國")
POS_AUTHOR = re.compile(r"作者[：:]\s*[\u4e00-\u9fff·]{2,6}")
POS_CLASSIC = re.compile(r"之|其|者|曰|矣|焉|哉|乎|兮")

NEG = re.compile(r"本院认为|本院認為|审判员|審判員|书记员|書記員|原告|被告|"
                 r"身份证|身份證|人民法院|人民检察院|有限公司|分公司|"
                 r"第[一二三四五六七八九十百千0-9]+条|法释|法釋|"
                 r"条例|條例|批复|批復|规定|規定|办法|辦法|"
                 r"人民政府|国务院|國務院|发展改革|住房建设|污染防治")


def score(title, text):
    head = (text or "")[:300]
    t = text or ""
    s = 0
    why = []
    if POS_DYN.search(head):
        s += 3
        why.append("朝代")
    if POS_AUTHOR.search(head):
        s += 2
        why.append("作者行")
    if "《" in (title or ""):
        s += 1
        why.append("书名号")
    if len(POS_CLASSIC.findall(t[:1500])) >= 3:
        s += 2
        why.append("文言")
    neg = NEG.findall(t[:3000])
    if neg:
        s -= min(8, len(neg) * 2)
        why.append(f"负例×{len(neg)}")
    return s, why


def acceptable(title, text, min_score=2, max_neg=0):
    """至少要 2 分（比如有朝代 + 作者行），且负例一个都不能有。"""
    s, why = score(title, text)
    neg = len(NEG.findall((text or "")[:3000]))
    return (s >= min_score and neg <= max_neg), s, why


def has_personal_info(text):
    return bool(re.search(r"\d{17}[\dXx]|身份证号|身份證號|住址|联系电话|聯繫電話", text or ""))
