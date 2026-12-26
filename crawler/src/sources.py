# -*- coding: utf-8 -*-
"""写死的来源清单 + URL 校验。

课程文档里出现的参考站点都在这里；UI 用下拉框选择，也允许“自定义 URL”。
新增站点只改这一个文件，避免爬虫、前端、文档三处各写一份。
"""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

# kind: wiki=MediaWiki API；poem=搜韵；museum=馆藏条目；library=古籍库；
#       generic=普通网页；image=图片站；custom=用户自己填
SOURCES = [
    {
        "id": "auto", "name": "自动（维基文库 + 共享资源）", "base": "",
        "kind": "auto", "search": True, "images": True,
        "note": "推荐：只填主题/关键词，自动搜索维基文库，必要时用共享资源补图；不用手动找 URL。",
    },
    {
        "id": "wikisource", "name": "维基文库", "base": "https://zh.wikisource.org",
        "kind": "wiki", "search": True, "images": False,
        "note": "公有领域古籍全文；API 稳定，推荐作为主来源。",
    },
    {
        "id": "souyun", "name": "搜韵", "base": "https://sou-yun.cn",
        "kind": "poem", "search": True, "images": False,
        "note": "诗词总集/别集；页面有导航，需清洗；限速 4 秒。",
    },
    {
        "id": "ctext", "name": "ctext 中国哲学书电子化计划", "base": "https://ctext.org",
        "kind": "generic", "search": False, "images": False,
        "note": "古籍全文与异文；部分页面需登录/有反爬，建议手动粘贴兜底。",
    },
    {
        "id": "ltfc", "name": "中华珍宝馆", "base": "https://g2.ltfc.net",
        "kind": "museum", "search": False, "images": True,
        "note": "书画/碑帖高清图与元数据；只抓已知条目页，不站内搜索。",
    },
    {
        "id": "dpm", "name": "故宫数字文物库", "base": "https://digicol.dpm.org.cn",
        "kind": "museum", "search": False, "images": True,
        "note": "故宫藏品元数据与图片；部分页面 JS 渲染，抓不到时用手动粘贴。",
    },
    {
        "id": "nlc", "name": "国家图书馆·中华古籍资源库", "base": "https://guji.nlc.cn",
        "kind": "library", "search": False, "images": True,
        "note": "善本影像/书目；多需登录，只做元数据与手动补录。",
    },
    {
        "id": "shidianguji", "name": "识典古籍", "base": "https://www.shidianguji.com",
        "kind": "generic", "search": False, "images": False,
        "note": "OCR 检索定位；结果要与影印本/维基文库对读。",
    },
    {
        "id": "shuge", "name": "书格", "base": "https://new.shuge.org",
        "kind": "generic", "search": False, "images": True,
        "note": "公有领域古籍 PDF/影像；只取条目页，不批量搬 PDF。",
    },
    {
        "id": "commons", "name": "维基共享资源", "base": "https://commons.wikimedia.org",
        "kind": "image", "search": True, "images": True,
        "note": "可复用图片；每张图单独看许可证，PD 与 CC BY-SA 分开标。",
    },
    {
        "id": "custom", "name": "自定义 URL", "base": "",
        "kind": "generic", "search": False, "images": True,
        "note": "任意公开网页；会做 SSRF/私网校验，不抓登录页。",
    },
]


def get_source(source_id: str) -> dict:
    for s in SOURCES:
        if s["id"] == source_id:
            return s
    return SOURCES[-1]


def source_name(source_id: str) -> str:
    return get_source(source_id)["name"]


def guess_source(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    for s in SOURCES:
        if s["base"]:
            base_host = (urlparse(s["base"]).hostname or "").lower()
            if host == base_host or host.endswith("." + base_host):
                return s["id"]
    return "custom"


def _is_public_ip(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return not (a.is_private or a.is_loopback or a.is_link_local or a.is_reserved
                or a.is_multicast or a.is_unspecified)


def check_url(url: str, allow_local: bool = False) -> tuple[bool, str]:
    """只允许 http/https 公网地址；默认拦 localhost/字面内网 IP。

    注意：不做 DNS 解析（很多教室/代理会把公网域名解析到 198.18.x.x，
    强制解析会误杀）。需要严格 SSRF 防护时设 CRAWLER_STRICT_SSRF=1。
    """
    import os
    p = urlparse((url or "").strip())
    if p.scheme not in ("http", "https"):
        return False, "只支持 http/https 链接"
    if not p.hostname:
        return False, "链接里没有域名"
    host = p.hostname.lower()
    if allow_local:
        return True, ""
    if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
        return False, "拒绝本机/内网地址"
    try:
        ipaddress.ip_address(host)
        literal_ip = True
    except ValueError:
        literal_ip = False
    if literal_ip and not _is_public_ip(host):
        return False, f"拒绝内网/保留地址：{host}"
    if os.environ.get("CRAWLER_STRICT_SSRF", "0") not in ("0", "false", "False"):
        try:
            infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == "https" else 80))
        except Exception as e:
            return False, f"域名解析失败：{e}"
        for info in infos:
            ip = info[4][0]
            if not _is_public_ip(ip):
                return False, f"拒绝内网/本机地址：{host} -> {ip}"
    return True, ""


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url
