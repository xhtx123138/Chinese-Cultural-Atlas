# -*- coding: utf-8 -*-
"""公共层：枚举、读写、HTTP（只用标准库）、分句、校验。"""
import json, os, re, time, urllib.request, urllib.parse, html, hashlib

TYPES = {"文献", "书法作品", "临本", "人物", "地点", "事件"}
RELS = {"创作", "临摹", "记载", "交游", "收藏", "题跋"}
STATUS = {"已核对", "待核对", "存疑"}
QTYPES = {"原文", "著录", "图版", "推断"}
NODE_KEYS = {"id", "topic", "name", "type", "dynasty", "source_url", "source_title",
             "status", "confidence", "note"}
EDGE_KEYS = {"id", "topic", "source", "target", "relation", "evidence", "source_url",
             "status", "confidence", "evidence_list"}
EV_KEYS = {"quote", "source_title", "source_url", "locator", "quote_type"}

UA = "CulturalGraphCourseProject/1.0 (student project; contact: team@example.com)"
SLEEP = 1.0  # 全局最小间隔（秒）

# 按域名分别限速：搜韵最严，维基次之
MIN_INTERVAL = {
    "sou-yun.cn": 4.0,
    "zh.wikisource.org": 0.8,
    "commons.wikimedia.org": 1.5,
    "zh.wikipedia.org": 1.5,
}
DEFAULT_INTERVAL = 1.0
_LAST = {}
_HITS429 = {}
_BLOCKED = {}      # host -> 解封时间戳（连续 429 后熔断）
BLOCK_SECONDS = 1800


def _guard(host):
    """熔断：某站连续 429 后，本轮直接跳过，不再拖慢整批。"""
    until = _BLOCKED.get(host)
    if until and time.time() < until:
        raise RuntimeError(f"{host} 已被限流，熔断中（剩 {int(until - time.time())} 秒）")
    if until:
        _BLOCKED.pop(host, None)
        _HITS429[host] = 0


def _throttle(host):
    iv = MIN_INTERVAL.get(host, DEFAULT_INTERVAL)
    gap = time.time() - _LAST.get(host, 0)
    if gap < iv:
        time.sleep(iv - gap)
    _LAST[host] = time.time()


def load(path):
    # utf-8-sig：兼容记事本/PowerShell 写出的 BOM
    return json.load(open(path, encoding="utf-8-sig"))


def dump(obj, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def http_get(url, cache_dir=None, timeout=30, retries=2):
    """带 UA、退避重试、可选磁盘缓存。缓存键 = url 的 sha1。"""
    host = urllib.parse.urlsplit(url).netloc
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    if cache_dir:
        p = os.path.join(cache_dir, key + ".txt")
        if os.path.exists(p):
            return open(p, encoding="utf-8").read()
    last = None
    for i in range(retries + 1):
        _guard(host)
        _throttle(host)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode("utf-8", "ignore")
            time.sleep(SLEEP)
            if cache_dir:
                os.makedirs(cache_dir, exist_ok=True)
                open(os.path.join(cache_dir, key + ".txt"), "w", encoding="utf-8").write(body)
            return body
        except Exception as e:  # 网络/HTTP 错误一律降级，不抛栈
            last = e
            code = getattr(e, "code", 0) or 0
            if code == 429:          # 被限流：间隔翻倍；连续 3 次就熔断 30 分钟
                MIN_INTERVAL[host] = min(30.0, MIN_INTERVAL.get(host, DEFAULT_INTERVAL) * 2)
                _HITS429[host] = _HITS429.get(host, 0) + 1
                if _HITS429[host] >= 2:
                    _BLOCKED[host] = time.time() + BLOCK_SECONDS
                    raise RuntimeError(f"{host} 连续被限流，熔断 {BLOCK_SECONDS//60} 分钟")
                time.sleep(8 * (i + 1))
            else:
                time.sleep(SLEEP * (i + 1))
        else:
            _HITS429[host] = 0
    raise RuntimeError(f"fetch failed: {url} ({last})")


def strip_html(s):
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\u3000]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def sentences(text):
    parts = re.split(r"(?<=[。！？；])", text)
    return [p.strip() for p in parts if 12 <= len(p.strip()) <= 300]


def validate(data):
    """返回 (errors, warns)。规则与 docs/data.md 9.1 的 check_data.py 一致。"""
    errors, warns = [], []
    topics = data.get("topics") or []
    names = {(t.get("name") or "").strip() for t in topics} - {""}
    if not names:
        errors.append("topics 为空")
    nid = set()
    for x in data.get("nodes") or []:
        i = x.get("id", "?")
        extra = set(x) - NODE_KEYS
        if extra:
            warns.append(f"[nodes {i}] 多余字段 {','.join(sorted(extra))}")
        if not re.fullmatch(r"n\d{4,5}", str(i)):
            errors.append(f"[nodes {i}] id 必须是 n0001 或 n00001 格式")
        elif len(str(i)) == 5 and str(i)[1] == "0" and re.fullmatch(r"n0\d{4}", str(i)):
            warns.append(f"[nodes {i}] 4 位 id 已弃用，建议迁移到 5 位")
        if i in nid:
            errors.append(f"[nodes {i}] id 重复")
        nid.add(i)
        if x.get("type") not in TYPES:
            errors.append(f"[nodes {i}] type 不在枚举内")
        if x.get("status") not in STATUS:
            errors.append(f"[nodes {i}] status 不在枚举内")
        if x.get("topic") not in names:
            errors.append(f"[nodes {i}] topic 未定义")
        c = x.get("confidence", 0.5)
        if not isinstance(c, (int, float)) or not 0 <= c <= 1:
            errors.append(f"[nodes {i}] confidence 越界")
    seen = set()
    for x in data.get("edges") or []:
        i = x.get("id", "?")
        extra = set(x) - EDGE_KEYS
        if extra:
            warns.append(f"[edges {i}] 多余字段 {','.join(sorted(extra))}")
        if not re.fullmatch(r"e\d{4,5}", str(i)):
            errors.append(f"[edges {i}] id 必须是 e0001 或 e00001 格式")
        s, t = x.get("source"), x.get("target")
        if s not in nid:
            errors.append(f"[edges {i}] source 悬空 {s}")
        if t not in nid:
            errors.append(f"[edges {i}] target 悬空 {t}")
        if s == t:
            errors.append(f"[edges {i}] 自环")
        if x.get("relation") not in RELS:
            errors.append(f"[edges {i}] relation 不在枚举内")
        if x.get("status") not in STATUS:
            errors.append(f"[edges {i}] status 不在枚举内")
        k = (s, t, x.get("relation"))
        if k in seen:
            errors.append(f"[edges {i}] 重复边")
        seen.add(k)
        for j, ev in enumerate(x.get("evidence_list") or [], 1):
            if not (ev.get("quote") or "").strip():
                errors.append(f"[edges {i}] 第{j}条 quote 为空")
            if ev.get("quote_type") not in QTYPES:
                errors.append(f"[edges {i}] 第{j}条 quote_type 非法")
        if x.get("status") == "已核对" and not (x.get("evidence_list") or x.get("evidence")):
            errors.append(f"[edges {i}] 已核对但无证据")
    return errors, warns
