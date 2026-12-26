# -*- coding: utf-8 -*-
"""DeepSeek 辅助审核：只给建议，不直接改数据。

- 不配 key / LLM_ENABLED=0 时完全跳过，主流程不受影响。
- 返回 JSON：supports / confidence / relation / reason
- 任何异常都降级为 None，不抛 500。
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

API_URL = "https://api.deepseek.com/chat/completions"
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
ENABLED = os.environ.get("LLM_ENABLED", "0") not in ("0", "false", "False")
TIMEOUT = int(os.environ.get("LLM_TIMEOUT", "25"))
DAILY_LIMIT = int(os.environ.get("LLM_DAILY_LIMIT", "50"))
API_KEY = ""

_CALLS = {"day": "", "n": 0}


def configure(api_key: str = "", enabled: bool = False, model: str = "deepseek-chat",
              daily_limit: int = 50) -> None:
    """由 settings.py 调用；没有 settings 时仍走环境变量。"""
    global API_KEY, ENABLED, MODEL, DAILY_LIMIT
    API_KEY = (api_key or "").strip()
    ENABLED = bool(enabled)
    MODEL = (model or "deepseek-chat").strip()[:60]
    DAILY_LIMIT = max(1, min(1000, int(daily_limit or 50)))


def api_key() -> str:
    return (API_KEY or os.environ.get("DEEPSEEK_API_KEY") or "").strip()


def enabled() -> bool:
    env_on = os.environ.get("LLM_ENABLED", "0") not in ("0", "false", "False", "")
    return bool((ENABLED or env_on) and api_key())


def status() -> dict:
    return {
        "enabled": enabled(),
        "has_key": bool(api_key()),
        "model": MODEL,
        "daily_limit": DAILY_LIMIT,
        "used_today": _CALLS["n"] if _CALLS["day"] == _today() else 0,
    }


def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _limit_ok() -> bool:
    if _CALLS["day"] != _today():
        _CALLS["day"] = _today()
        _CALLS["n"] = 0
    return _CALLS["n"] < DAILY_LIMIT


SYSTEM = (
    "你是古籍与书法数据审核助手。你的任务不是创作，而是判断给定的原文片段是否支持一条待验证说法。"
    "只输出一个 JSON 对象，不要 markdown，不要解释。字段："
    '{"supports": true/false, "confidence": 0.0-1.0, "relation": "创作|临摹|记载|交游|收藏|题跋|无", '
    '"reason": "不超过60字的中文理由"}。'
    "如果原文没有直接支持，supports=false，confidence 不要高于 0.4；不要编造原文。"
)


def analyze(quote: str, claim: str, context: str = "") -> dict | None:
    if not enabled() or not _limit_ok():
        return None
    quote = (quote or "").strip()[:1200]
    claim = (claim or "").strip()[:500]
    context = (context or "").strip()[:1200]
    if not quote or not claim:
        return None
    user = f"原文片段：\n{quote}\n\n待验证说法：\n{claim}\n\n页面上下文：\n{context}\n\n请判断并只输出 JSON。"
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        "temperature": 0,
        "max_tokens": 400,
        "stream": False,
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key()}",
    })
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read(200000).decode("utf-8", "ignore")
        _CALLS["n"] += 1
        data = json.loads(raw)
        text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I | re.S).strip()
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        obj = json.loads(m.group(0))
        supports = obj.get("supports")
        if isinstance(supports, str):
            supports = supports.lower() in ("true", "yes", "1", "是")
        conf = obj.get("confidence", 0)
        try:
            conf = float(conf)
        except Exception:
            conf = 0.0
        conf = max(0.0, min(1.0, conf))
        rel = str(obj.get("relation") or "无").strip()
        if rel not in ("创作", "临摹", "记载", "交游", "收藏", "题跋", "无"):
            rel = "无"
        return {
            "supports": bool(supports),
            "confidence": round(conf, 3),
            "relation": rel,
            "reason": str(obj.get("reason") or "")[:200],
        }
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}"}
    except Exception as e:
        return {"error": str(e)[:160]}
