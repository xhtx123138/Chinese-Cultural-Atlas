# -*- coding: utf-8 -*-
"""本地设置：API key、LLM、代理、robots、默认来源等。

- 文件在 DATA_HOME/settings.json（exe 目录不可写时自动退到 LocalAppData）。
- key 只写入本地文件，不返回给前端；前端只看 has_key / 掩码。
- 保存后立即应用到 llm / fetch；端口/是否自动开浏览器需重启。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import fetch
import llm
import paths
import score
from sources import get_source

SETTINGS_PATH = paths.DATA_HOME / "settings.json"

DEFAULTS = {
    "llm_api_key": "",
    "llm_enabled": False,
    "llm_model": "deepseek-chat",
    "llm_daily_limit": 50,
    "proxy": "",
    "respect_robots": False,
    "rate_limit": 1.0,
    "default_source": "auto",
    "default_limit": 3,
    "auto_images": True,
    "open_browser": True,
    "port": 5100,
    "auto_pass": 0.60,
    "high": 0.85,
}

_CACHE = dict(DEFAULTS)
_PROXY_LAST = ""


def _read() -> dict:
    try:
        if SETTINGS_PATH.exists():
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _bool(v, default=False) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.lower() not in ("0", "false", "no", "off", "")
    return default


def _int(v, default, lo, hi) -> int:
    try:
        return max(lo, min(hi, int(v)))
    except Exception:
        return default


def _float(v, default, lo, hi) -> float:
    try:
        return max(lo, min(hi, float(v)))
    except Exception:
        return default


def load() -> dict:
    global _CACHE
    raw = _read()
    data = dict(DEFAULTS)
    data.update({k: raw[k] for k in DEFAULTS if k in raw})
    data["llm_enabled"] = _bool(data["llm_enabled"])
    data["respect_robots"] = _bool(data["respect_robots"])
    data["auto_images"] = _bool(data["auto_images"], True)
    data["open_browser"] = _bool(data["open_browser"], True)
    data["llm_model"] = str(data["llm_model"] or "deepseek-chat")[:60]
    data["llm_daily_limit"] = _int(data["llm_daily_limit"], 50, 1, 1000)
    data["rate_limit"] = _float(data["rate_limit"], 1.0, 0.2, 10.0)
    data["default_limit"] = _int(data["default_limit"], 3, 1, 20)
    data["port"] = _int(data["port"], 5100, 5000, 65535)
    data["auto_pass"] = _float(data["auto_pass"], 0.60, 0.0, 1.0)
    data["high"] = _float(data["high"], 0.85, 0.0, 1.0)
    if data["high"] < data["auto_pass"]:
        data["high"] = data["auto_pass"]
    data["default_source"] = str(data["default_source"] or "auto")
    try:
        get_source(data["default_source"])
    except Exception:
        data["default_source"] = "auto"
    data["proxy"] = str(data["proxy"] or "").strip()[:300]
    _CACHE = data
    apply(data)
    return data


def apply(data: dict | None = None) -> None:
    global _PROXY_LAST
    d = data or _CACHE
    llm.configure(
        api_key=d.get("llm_api_key") or "",
        enabled=bool(d.get("llm_enabled")),
        model=d.get("llm_model") or "deepseek-chat",
        daily_limit=int(d.get("llm_daily_limit") or 50),
    )
    fetch.configure(
        respect_robots=bool(d.get("respect_robots")),
        rate_limit=float(d.get("rate_limit") or 1.0),
        proxy=d.get("proxy") or "",
    )
    score.configure(float(d.get("auto_pass") or 0.60), float(d.get("high") or 0.85))
    # 启动/重启时 app.py 会读这些环境变量；运行中的服务器端口不会变。
    # 已显式设置的环境变量优先（方便命令行/测试覆盖）。
    os.environ.setdefault("CRAWLER_RESPECT_ROBOTS", "1" if d.get("respect_robots") else "0")
    os.environ.setdefault("CRAWLER_PORT", str(d.get("port") or 5100))
    os.environ.setdefault("CRAWLER_OPEN", "1" if d.get("open_browser") else "0")
    if d.get("proxy"):
        os.environ["HTTP_PROXY"] = d["proxy"]
        os.environ["HTTPS_PROXY"] = d["proxy"]
        _PROXY_LAST = d["proxy"]
    elif _PROXY_LAST:
        for k in ("HTTP_PROXY", "HTTPS_PROXY"):
            if os.environ.get(k) == _PROXY_LAST:
                os.environ.pop(k, None)
        _PROXY_LAST = ""


def save(patch: dict) -> dict:
    global _CACHE
    data = dict(_CACHE)
    for k in DEFAULTS:
        if k in patch:
            data[k] = patch[k]
    # key：空字符串表示“不修改”；__CLEAR__ 表示清除
    if "llm_api_key" in patch:
        v = str(patch.get("llm_api_key") or "")
        if v == "__CLEAR__":
            data["llm_api_key"] = ""
        elif v.strip():
            data["llm_api_key"] = v.strip()
    data["llm_enabled"] = _bool(data.get("llm_enabled"))
    data["respect_robots"] = _bool(data.get("respect_robots"))
    data["auto_images"] = _bool(data.get("auto_images"), True)
    data["open_browser"] = _bool(data.get("open_browser"), True)
    data["llm_model"] = str(data.get("llm_model") or "deepseek-chat")[:60]
    data["llm_daily_limit"] = _int(data.get("llm_daily_limit"), 50, 1, 1000)
    data["rate_limit"] = _float(data.get("rate_limit"), 1.0, 0.2, 10.0)
    data["default_limit"] = _int(data.get("default_limit"), 3, 1, 20)
    data["port"] = _int(data.get("port"), 5100, 5000, 65535)
    data["auto_pass"] = _float(data.get("auto_pass"), 0.60, 0.0, 1.0)
    data["high"] = _float(data.get("high"), 0.85, 0.0, 1.0)
    if data["high"] < data["auto_pass"]:
        data["high"] = data["auto_pass"]
    data["default_source"] = str(data.get("default_source") or "auto")
    try:
        get_source(data["default_source"])
    except Exception:
        data["default_source"] = "auto"
    data["proxy"] = str(data.get("proxy") or "").strip()[:300]
    _CACHE = data
    try:
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        raise RuntimeError(f"设置保存失败：{e}")
    apply(data)
    return data


def public() -> dict:
    d = dict(_CACHE)
    key = d.pop("llm_api_key", "")
    d["has_key"] = bool(key)
    d["api_key_masked"] = (key[:4] + "…" + key[-4:]) if len(key) >= 10 else ("已保存" if key else "")
    d["settings_path"] = str(SETTINGS_PATH)
    return d


load()
