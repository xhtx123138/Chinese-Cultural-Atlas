# -*- coding: utf-8 -*-
"""HTTP 抓取：带 UA、限速、robots、超时、大小上限、图片下载。

只用标准库。所有外部请求都从这里过，方便统一加日志/限速/错误处理。
"""
from __future__ import annotations

import hashlib
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

from sources import check_url

UA = os.environ.get(
    "CRAWLER_UA",
    "CultureGraphCourseProject/2.0 (student project; contact: team@example.com)",
)
TIMEOUT = int(os.environ.get("CRAWLER_TIMEOUT", "20"))
MAX_HTML = int(os.environ.get("CRAWLER_MAX_HTML", str(5 * 1024 * 1024)))
MAX_IMAGE = int(os.environ.get("CRAWLER_MAX_IMAGE", str(8 * 1024 * 1024)))
RESPECT_ROBOTS = os.environ.get("CRAWLER_RESPECT_ROBOTS", "0") not in ("0", "false", "False")

_LAST: dict[str, float] = {}
_ROBOTS: dict[str, urllib.robotparser.RobotFileParser | None] = {}
_MIN_INTERVAL = {
    "sou-yun.cn": 4.0,
    "zh.wikisource.org": 1.0,
    "commons.wikimedia.org": 1.5,
}
_DEFAULT_INTERVAL = 1.0


def configure(respect_robots: bool | None = None, rate_limit: float | None = None,
              proxy: str = "") -> None:
    """由 settings.py 调用，保存后立即生效（无需重启）。"""
    global RESPECT_ROBOTS, _DEFAULT_INTERVAL
    if respect_robots is not None:
        RESPECT_ROBOTS = bool(respect_robots)
        _ROBOTS.clear()
    if rate_limit is not None:
        _DEFAULT_INTERVAL = max(0.2, min(10.0, float(rate_limit)))
    if proxy:
        os.environ["HTTP_PROXY"] = proxy
        os.environ["HTTPS_PROXY"] = proxy


class FetchError(RuntimeError):
    pass


def _throttle(host: str) -> None:
    iv = max(_MIN_INTERVAL.get(host, _DEFAULT_INTERVAL), _DEFAULT_INTERVAL)
    gap = time.time() - _LAST.get(host, 0)
    if gap < iv:
        time.sleep(iv - gap)
    _LAST[host] = time.time()


def _robots_for(url: str) -> urllib.robotparser.RobotFileParser | None:
    p = urllib.parse.urlsplit(url)
    key = f"{p.scheme}://{p.netloc}"
    if key in _ROBOTS:
        return _ROBOTS[key]
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(key + "/robots.txt")
    try:
        req = urllib.request.Request(key + "/robots.txt", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=6) as r:
            body = r.read(200000).decode("utf-8", "ignore")
        rp.parse(body.splitlines())
    except Exception:
        rp = None
    _ROBOTS[key] = rp
    return rp


def _check_robots(url: str) -> None:
    if not RESPECT_ROBOTS:
        return
    rp = _robots_for(url)
    if rp is not None and not rp.can_fetch(UA, url):
        raise FetchError("robots.txt 不允许抓取这个页面；请改用手动粘贴，或设置 CRAWLER_RESPECT_ROBOTS=0 仅课程演示")


def decode_body(body: bytes, content_type: str = "") -> str:
    """先看 header，再看 meta charset，最后按 utf-8/gb18030/big5 试。"""
    charsets = []
    m = re.search(r"charset=([\w\-]+)", content_type or "", re.I)
    if m:
        charsets.append(m.group(1))
    head = body[:4096].decode("ascii", "ignore")
    m = re.search(r"<meta[^>]+charset=[\"']?([\w\-]+)", head, re.I)
    if m:
        charsets.append(m.group(1))
    charsets += ["utf-8", "gb18030", "big5"]
    for cs in charsets:
        try:
            return body.decode(cs, "strict")
        except (UnicodeDecodeError, LookupError):
            continue
    return body.decode("utf-8", "ignore")


def http_get(url: str, allow_local: bool = False, timeout: int = TIMEOUT,
             max_bytes: int = MAX_HTML, respect_robots: bool = True) -> dict:
    url = (url or "").strip()
    ok, why = check_url(url, allow_local=allow_local)
    if not ok:
        raise FetchError(why)
    host = urllib.parse.urlsplit(url).hostname or ""
    if respect_robots:
        _check_robots(url)
    _throttle(host)

    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        "Accept-Encoding": "identity",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise FetchError(f"页面超过 {max_bytes // 1024 // 1024}MB 上限")
            return {
                "url": url,
                "final_url": r.geturl(),
                "status": getattr(r, "status", 200),
                "headers": dict(r.headers.items()),
                "body": body,
                "text": decode_body(body, r.headers.get("Content-Type", "")),
            }
    except urllib.error.HTTPError as e:
        raise FetchError(f"HTTP {e.code}：{e.reason}") from e
    except urllib.error.URLError as e:
        raise FetchError(f"网络错误：{e.reason}") from e
    except TimeoutError as e:
        raise FetchError(f"超时（{timeout}s）") from e


def fetch_image(url: str, media_dir: Path, page_url: str = "",
                allow_local: bool = False) -> dict:
    url = (url or "").strip()
    ok, why = check_url(url, allow_local=allow_local)
    if not ok:
        raise FetchError(why)
    host = urllib.parse.urlsplit(url).hostname or ""
    _throttle(host)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if not ctype.startswith("image/"):
                raise FetchError(f"不是图片：{ctype or 'unknown'}")
            body = r.read(MAX_IMAGE + 1)
            if len(body) > MAX_IMAGE:
                raise FetchError("图片超过 8MB 上限")
    except urllib.error.HTTPError as e:
        raise FetchError(f"图片 HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise FetchError(f"图片网络错误：{e.reason}") from e

    ext = {
        "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
        "image/gif": ".gif", "image/svg+xml": ".svg", "image/bmp": ".bmp",
    }.get(ctype, ".bin")
    h = hashlib.sha256(body).hexdigest()
    media_dir.mkdir(parents=True, exist_ok=True)
    path = media_dir / (h[:20] + ext)
    path.write_bytes(body)
    return {
        "url": url, "page_url": page_url, "local_path": str(path),
        "mime": ctype, "bytes": len(body), "hash": h,
    }


def resolve_url(base: str, href: str) -> str:
    return urllib.parse.urljoin(base, (href or "").strip())
