# -*- coding: utf-8 -*-
"""离线冒烟测试：不联网，验证抽取/清洗/评分/打包不会造自环。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

tmp = Path(tempfile.mkdtemp(prefix="crawler-smoke-"))
os.environ["CRAWLER_DB"] = str(tmp / "test.db")
os.environ["CRAWLER_MEDIA"] = str(tmp / "media")
os.environ["CRAWLER_EXPORTS"] = str(tmp / "exports")

import clean  # noqa: E402
import db  # noqa: E402
import extract  # noqa: E402
import package  # noqa: E402
import score  # noqa: E402


def main() -> int:
    html = """<html><head><title>兰亭集序 - 维基文库</title>
    <meta name="description" content="兰亭集序"></head><body>
    <nav>首页 登录</nav><div class="mw-parser-output"><h1>兰亭集序</h1>
    <p>永和九年，岁在癸丑，暮春之初，会于会稽山阴之兰亭，修禊事也。</p>
    <p>群贤毕至，少长咸集。</p></div><footer>版权所有</footer></body></html>"""
    ex = extract.extract(html, "https://zh.wikisource.org/wiki/蘭亭集序")
    assert ex["title"].startswith("兰亭集序"), ex["title"]
    text = clean.clean_text(ex["raw_text"])
    assert "永和九年" in text, text
    sents = clean.split_sentences(text)
    assert sents, "没有切出句子"
    assert clean.guess_type("兰亭集序", text, {}) == "文献"
    r, detail = score.rule_score({
        "source_url": "https://zh.wikisource.org/wiki/蘭亭集序",
        "source_title": "兰亭集序", "name": "兰亭集序", "quote": sents[0],
        "author": "王羲之", "dynasty": "东晋", "locator": "正文",
    }, {"cleaned_text": text, "raw_text": text, "author": "王羲之", "dynasty": "东晋"})
    assert 0 <= r <= 1, r
    assert detail["quote"] >= 0.85, detail

    db.init()
    db.create_job("j1", "custom", "兰亭", {})
    pid = db.add_page("j1", "https://example.org/a", "https://example.org/a", "example.org",
                      "兰亭集序", "王羲之", "东晋", "", text, text,
                      {"名称": "兰亭集序"}, [], 200, "hash")
    db.add_candidate(job_id="j1", page_id=pid, topic="兰亭", kind="node",
                     name="兰亭集序", type="文献", dynasty="东晋", author="王羲之",
                     source_title="兰亭集序", source_url="https://example.org/a",
                     quote=sents[0], quote_type="原文", confidence=0.75,
                     rule_score=0.75, status="auto_pass", data_status="待核对")
    db.add_candidate(job_id="j1", page_id=pid, topic="兰亭", kind="evidence",
                     name="兰亭集序", type="文献", relation="记载",
                     source_title="兰亭集序", source_url="https://example.org/a",
                     quote=sents[0], quote_type="原文", confidence=0.75,
                     rule_score=0.75, status="auto_pass", data_status="待核对",
                     subject="兰亭集序")
    out = package.build_package("j1", "兰亭")
    assert out.exists(), out
    with zipfile.ZipFile(out) as z:
        data = json.loads(z.read("data.json").decode("utf-8"))
        assert data["nodes"], data
        for e in data["edges"]:
            assert e["source"] != e["target"], ("自环", e)
    print("OK", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
