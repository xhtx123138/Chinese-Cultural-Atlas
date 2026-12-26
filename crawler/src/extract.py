# -*- coding: utf-8 -*-
"""HTML 抽取：标题、作者/朝代、正文、元数据、图片。

不依赖 BeautifulSoup/readability，用标准库 HTMLParser。
对维基文库/搜韵/博物馆页做少量站点适配；抽不到就明确报错，交给手动粘贴。
"""
from __future__ import annotations

import hashlib
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

SKIP_TAGS = {"script", "style", "noscript", "nav", "header", "footer", "aside",
             "form", "svg", "canvas", "iframe", "template"}
SKIP_CLASS = {"mw-editsection", "noprint", "ws-noexport", "toc", "mw-jump-link",
              "printfooter", "catlinks", "navbox", "sistersitebox", "metadata",
              "breadcrumb", "breadcrumbs", "sidebar", "advertisement", "ads",
              "cookie", "footer", "header", "nav", "menu", "toolbar"}
BLOCK_TAGS = {"p", "li", "blockquote", "figcaption", "h1", "h2", "h3", "h4",
              "h5", "h6", "td", "th", "dd", "dt", "pre"}
VOID_TAGS = {"img", "meta", "link", "br", "hr", "input", "source", "area", "base",
             "col", "embed", "param", "track", "wbr"}
BAD_IMG = re.compile(r"(logo|icon|avatar|sprite|blank|spacer|pixel|1x1|tracking|"
                     r"qrcode|qr-code|share|wechat|weibo|banner_ad|wordmark|"
                     r"static/images|/static/|footer|75_percent|mediawiki_compact|"
                     r"OOjs)", re.I)


class PageParser(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title = ""
        self.meta: dict[str, str] = {}
        self.blocks: list[tuple[str, str]] = []
        self.images: list[dict] = []
        self.links: list[str] = []
        self.headings: list[str] = []
        self._skip: list[str] = []
        self._in_title = False
        self._in_heading = False
        self._heading_tag = ""
        self._buf: list[str] = []
        self._current_tag = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        a = {k.lower(): (v or "") for k, v in attrs}
        cls = (a.get("class", "") + " " + a.get("id", "")).lower()
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key and a.get("content"):
                self.meta[key] = a["content"].strip()
        if tag == "img":
            src = a.get("src") or a.get("data-src") or a.get("data-original") or a.get("data-lazy-src")
            if src:
                from fetch import resolve_url
                full = resolve_url(self.base_url, src)
                alt = a.get("alt", "").strip()
                if not BAD_IMG.search(full + " " + alt):
                    self.images.append({"url": full, "alt": alt})
        if tag == "a" and a.get("href"):
            from fetch import resolve_url
            self.links.append(resolve_url(self.base_url, a["href"]))

        # 只按“完整的 class token”跳过，避免 html class 里带 header/nav 字样
        # 把整个文档误判成导航。
        tokens = set(re.split(r"\s+", cls.strip())) if cls.strip() else set()
        skip = tag in SKIP_TAGS or (tag not in ("html", "body", "main") and bool(tokens & SKIP_CLASS))
        if skip:
            if tag not in VOID_TAGS:
                self._skip.append(tag)
            return

        if tag in ("h1", "h2", "h3"):
            self._in_heading = True
            self._heading_tag = tag
            self._buf = []
        if tag in BLOCK_TAGS or tag == "div":
            self._current_tag = tag
            self._buf = []
        if tag == "br":
            self._buf.append("\n")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        if self._skip:
            # 正常闭合：弹出栈顶；畸形 HTML：弹到匹配的那个标签为止
            if tag == self._skip[-1]:
                self._skip.pop()
            elif tag in self._skip:
                while self._skip and self._skip[-1] != tag:
                    self._skip.pop()
                if self._skip:
                    self._skip.pop()
            return
        if tag in ("h1", "h2", "h3") and self._in_heading:
            text = _norm("".join(self._buf))
            if text:
                self.headings.append(text)
                self.blocks.append((tag, text))
            self._in_heading = False
            self._buf = []
        if tag in BLOCK_TAGS or tag == "div":
            text = _norm("".join(self._buf))
            if text:
                self.blocks.append((tag if tag != "div" else "p", text))
            self._buf = []
            self._current_tag = ""
        if tag == "tr":
            text = _norm("".join(self._buf))
            if text:
                self.blocks.append(("tr", text))
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
            return
        if self._skip:
            return
        if self._in_heading:
            self._buf.append(data)
            return
        if self._current_tag:
            self._buf.append(data)
        else:
            self._buf.append(data)


def _norm(s: str) -> str:
    s = (s or "").replace("\u3000", " ").replace("\xa0", " ")
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


def _meta(p: PageParser, *keys: str) -> str:
    for k in keys:
        v = p.meta.get(k.lower())
        if v:
            return v.strip()
    return ""


def _find_author(text: str) -> str:
    m = re.search(r"(?:作者|撰文|撰稿人|撰|书)\s*[：:]\s*([\u4e00-\u9fff·]{2,8})", text)
    if m:
        return m.group(1)
    m = re.search(r"([\u4e00-\u9fff·]{2,4})\s*[（(]?(?:唐|宋|元|明|清|东晋|北宋|南宋|魏晋)[）)]?\s*[·•]", text)
    return m.group(1) if m else ""


def _find_dynasty(text: str) -> str:
    m = re.search(r"(先秦|秦|汉|漢|魏晋|魏晉|南北朝|隋|唐|五代|北宋|南宋|宋|辽|遼|金|元|明|清|民国|民國)", text)
    return m.group(1) if m else ""


def _find_metadata(text: str) -> dict:
    fields = ["年代", "朝代", "材质", "尺寸", "形式", "收藏", "钤印", "作者", "名称",
              "质地", "功能", "版本", "索书号", "收藏单位", "四部分类"]
    out = {}
    for f in fields:
        m = re.search(re.escape(f) + r"\s*[：:]\s*([^\n]{1,100})", text)
        if m:
            out[f] = m.group(1).strip()
    # “标签一行、值下一行”的排版
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    for i, line in enumerate(lines[:-1]):
        if line in fields and line not in out:
            nxt = lines[i + 1]
            if nxt not in fields and len(nxt) <= 100:
                out[line] = nxt
    return out


def extract(html: str, url: str) -> dict:
    p = PageParser(url)
    try:
        p.feed(html or "")
    except Exception:
        pass
    p.close()

    blocks = []
    seen = set()
    for tag, text in p.blocks:
        t = _norm(text)
        if len(t) < 2:
            continue
        # 去掉重复的导航/页脚短句
        if t in seen:
            continue
        seen.add(t)
        blocks.append(t)
    text = "\n".join(blocks)

    title = _norm(p.title) or _meta(p, "og:title", "twitter:title")
    if not title and p.headings:
        title = p.headings[0]
    title = re.sub(r"\s*[-_|｜].*?(维基文库|维基百科|搜韵|故宫|珍宝馆|ctext|书格).*$", "", title).strip()
    if not title:
        title = urlparse(url).path.rsplit("/", 1)[-1] or url

    desc = _meta(p, "og:description", "description", "twitter:description")
    author = _meta(p, "author", "article:author") or _find_author(text[:3000])
    dynasty = _find_dynasty(title + " " + text[:2000])
    metadata = _find_metadata(text)
    metadata.setdefault("名称", title)
    if author:
        metadata.setdefault("作者", author)
    if dynasty:
        metadata.setdefault("年代", dynasty)

    images = []
    seen_img = set()
    for img in p.images:
        u = img["url"]
        if u in seen_img:
            continue
        seen_img.add(u)
        images.append(img)
        if len(images) >= 30:
            break

    raw = text
    cleaned = text  # 清洗在 clean.py 做，这里保留原文
    digest = hashlib.sha256((title + "\n" + text).encode("utf-8", "ignore")).hexdigest()
    return {
        "url": url,
        "site": urlparse(url).hostname or "",
        "title": title,
        "author": author,
        "dynasty": dynasty,
        "description": desc,
        "raw_text": raw,
        "cleaned_text": cleaned,
        "metadata": metadata,
        "images": images,
        "headings": p.headings[:20],
        "content_hash": digest,
        "text_length": len(text),
    }
