# -*- coding: utf-8 -*-
"""清洗、切句、类型/关系猜测。

原则：宁可少抽，不要编。清洗只删“明显不是正文”的东西，不重写原文。
"""
from __future__ import annotations

import re
from html import unescape

TYPES = ["文献", "书法作品", "临本", "人物", "地点", "事件"]
RELS = ["创作", "临摹", "记载", "交游", "收藏", "题跋"]
QUOTE_TYPES = ["原文", "著录", "图版", "推断"]

BOILER = re.compile(
    r"(首页|登录|注册|关于我们|联系我们|版权声明|免责声明|隐私政策|网站地图|"
    r"版权所有|Copyright|All Rights Reserved|ICP备|公网安备|客服|扫码|关注微信|"
    r"上一篇|下一篇|返回列表|分享到|打印本页|收藏本页|阅读原文|"
    r"姊妹计划|维基百科|维基文库|编辑|查看历史|讨论|导航|工具箱|"
    r"Public domain|公有领域|公有領域|falsefalse|搜索|添加话题|添加話題|种语言|語言|"
    r"需要指定公元的紀年|需要指定公元的纪年|添加语言|添加語言|"
    r"^下载$|^竖排$|^豎排$|^橫排$|^横排$)"
)

# 只覆盖课题常用字，用于繁简/异体比较；不追求完整 OpenCC。
_T2S = {
    "蘭": "兰", "亭": "亭", "集": "集", "序": "序", "書": "书", "畫": "画",
    "臨": "临", "摹": "摹", "題": "题", "跋": "跋", "記": "记", "錄": "录",
    "藏": "藏", "閣": "阁", "樓": "楼", "臺": "台", "灣": "湾", "廣": "广",
    "東": "东", "晉": "晋", "興": "兴", "學": "学", "會": "会", "陰": "阴",
    "陽": "阳", "點": "点", "語": "语", "說": "说", "論": "论", "讀": "读",
    "黃": "黄", "蘆": "芦", "廬": "庐", "蘇": "苏", "軾": "轼", "趙": "赵",
    "顏": "颜", "歐": "欧", "陽": "阳", "詢": "询", "虞": "虞", "褚": "褚",
    "馮": "冯", "蕭": "萧", "辯": "辩", "才": "才", "乾": "乾", "隆": "隆",
    "紹": "绍", "聖": "圣", "慶": "庆", "曆": "历", "歷": "历", "寧": "宁",
    "觀": "观", "寶": "宝", "貝": "贝", "館": "馆", "國": "国", "圖": "图",
    "館": "馆", "檔": "档", "案": "案", "卷": "卷", "軸": "轴", "冊": "册",
    "墨": "墨", "跡": "迹", "蹟": "迹", "碑": "碑", "帖": "帖", "詩": "诗",
    "詞": "词", "賦": "赋", "傳": "传", "志": "志", "考": "考", "贊": "赞",
    "銘": "铭", "表": "表", "啟": "启", "禊": "禊", "觴": "觞", "詠": "咏",
}
T2S_TABLE = str.maketrans(_T2S)


def to_simplified(s: str) -> str:
    return (s or "").translate(T2S_TABLE)
NAV_LINE = re.compile(r"^[\s\|·•\-—/\\]+$")


def unescape_all(s: str) -> str:
    return unescape(s or "").replace("\u3000", " ").replace("\xa0", " ")


def clean_text(text: str) -> str:
    s = unescape_all(text)
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = re.sub(r"<ref[^>]*>.*?</ref>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^>]*/>", " ", s, flags=re.I)
    s = re.sub(r"\{\{[^{}]{0,300}\}\}", " ", s)
    s = re.sub(r"\[\[(?:File|文件|Image|图像):[^\]]*\]\]", " ", s, flags=re.I)
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"^==+\s*(.*?)\s*==+$", r"\1", s, flags=re.M)
    s = re.sub(r"\[\d{1,3}\]", " ", s)
    # 维基文库的维护模板/语言栏，常粘在正文第一句前面
    s = re.sub(r"需要指定公元的[紀纪]年", " ", s)
    s = re.sub(r"添加语言|添加語言|添加话题|添加話題", " ", s)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)

    out = []
    for line in s.splitlines():
        line = line.strip()
        if not line or NAV_LINE.match(line):
            continue
        if len(line) <= 3 and BOILER.search(line):
            continue
        if BOILER.search(line) and len(line) < 40:
            continue
        out.append(line)
    return "\n".join(out).strip()


def split_sentences(text: str, lo: int = 8, hi: int = 300) -> list[str]:
    # 维基/竖排版会用 <br> 把一句话拆成很多行；先合并单行换行，再按句号切。
    normalized = re.sub(r"[ \t]*\n[ \t]*", "", text or "")
    parts = re.split(r"(?<=[。！？；])", normalized)
    out, seen = [], set()
    for p in parts:
        p = p.strip(" \t，,；;")
        if not (lo <= len(p) <= hi):
            continue
        # 竖排/横排两版正文常常只差几个字；用前 30 字做近似去重
        key = compact(p)[:30]
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def compact(s: str) -> str:
    return re.sub(r"[\s\u3000，。；：、！？,.;:!?…—\-–·「」『』〈〉《》〔〕（）()\[\]\"'“”‘’]", "", s or "")


def quote_in_page(quote: str, page_text: str) -> str:
    """返回 exact / cleaned / fuzzy / none。"""
    q = (quote or "").strip()
    if not q:
        return "none"
    if q in (page_text or ""):
        return "exact"
    if compact(q) and compact(q) in compact(page_text):
        return "cleaned"
    # 简单模糊：取前 12 字/后 12 字任一段命中
    cq = compact(q)
    if len(cq) >= 16:
        head, tail = cq[:12], cq[-12:]
        cp = compact(page_text)
        if head in cp or tail in cp:
            return "fuzzy"
    return "none"


def guess_type(title: str, text: str = "", metadata: dict | None = None) -> str:
    """先看标题（标题最可靠），再看元数据，最后才看正文关键词。

    六类枚举是封闭的；画作没有“绘画”类，暂归“书法作品”并在 note 里说明。
    """
    t = (title or "").strip()
    md = metadata or {}
    body = (text or "")[:800]

    if re.search(r"(临本|摹本|拓本|双钩|響搨)", t):
        return "临本"
    if re.search(r"(帖|碑|卷|轴|册|墨迹|法书|图)", t):
        return "书法作品"
    if re.search(r"(雅集|之会|之會|之游|之遊|之变|之變|起义|起義|讲会|講會|修禊|之战|之戰|之乱|之亂)", t):
        return "事件"
    if re.search(r"(寺|山|楼|樓|阁|閣|亭|祠|陵|书院|書院|故居|遗址|遺址|古镇|古鎮)$", t):
        return "地点"
    if re.search(r"(序|记|記|赋|賦|诗|詩|词|詞|书|書|志|传|傳|集|考|录|錄|表|铭|銘|赞|贊|论|論|说|說|文)$", t):
        return "文献"
    if md.get("尺寸") or md.get("材质") or md.get("钤印"):
        return "书法作品"
    if re.search(r"(雅集|之会|之會|之游|之遊|之变|之變|起义|起義|讲会|講會|修禊|之战|之戰|之乱|之亂)", body):
        return "事件"
    if re.search(r"(位于|位於|境内|境內|今属|今屬|省|县|縣|市|山|寺|楼|樓|阁|閣|亭|祠|陵|书院|書院|故居|遗址|遺址)", body):
        return "地点"
    if re.search(r"(作者|生卒|字|号|號|诗人|詩人|书法家|書法家|画家|畫家|进士|進士|官员|官員|皇帝|先生)", body):
        return "人物"
    return "文献"


def guess_relation(text: str) -> str:
    """关键词 → 六种关系；多命中取最先出现的。"""
    rules = [
        ("临摹", r"临|臨|摹|拓|刻本|石本|双钩|響搨"),
        ("收藏", r"藏|内府|內府|钤|鈐|购|購|入藏|秘府"),
        ("题跋", r"跋|题|題|观款|觀款"),
        ("交游", r"交游|同游|同遊|雅集|会|會|宴|访|訪|唱和"),
        ("创作", r"作|撰|书|書|赋|賦|诗|詩|词|詞|画|畫"),
        ("记载", r"载|載|记|記|录|錄|著录|著錄|志|传|傳"),
    ]
    hits = []
    for rel, pat in rules:
        m = re.search(pat, text or "")
        if m:
            hits.append((m.start(), rel))
    return sorted(hits)[0][1] if hits else "记载"


def infer_year(text: str) -> str:
    """从‘永和九年’‘元丰五年’‘庆历四年’这类文字里取一个年号纪年，不换算公元。"""
    m = re.search(r"(永和|元丰|元豐|庆历|慶曆|绍圣|紹聖|熙宁|熙寧|嘉祐|贞观|貞觀|"
                  r"乾隆|康熙|至正|洪武|永乐|永樂|万历|萬曆|崇祯|崇禎)[一二三四五六七八九十百零〇]+年", text or "")
    return m.group(0) if m else ""


def extract_known_names(text: str, names: list[str]) -> list[str]:
    s = text or ""
    out = []
    for n in names:
        n = (n or "").strip()
        if len(n) >= 2 and n in s:
            out.append(n)
    return out
