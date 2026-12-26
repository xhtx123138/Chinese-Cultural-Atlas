# -*- coding: utf-8 -*-
"""地名 → 经纬度（本地优先，可选 Nominatim）。

设计原则：
- 常用文化地点用 data/geo/gazetteer.json，坐标准确、可离线、可人工审；
- 未知地名不硬造坐标；只有显式设置 GEOCODER=nominatim 才联网查询；
- 联网结果写 data/geo/cache.json，并在返回值里标记 source=nominatim，供人工复核。
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("WENMAI_DATA", str(BASE.parent / "data")))
GAZETTEER = DATA_DIR / "geo" / "gazetteer.json"
CACHE = DATA_DIR / "geo" / "cache.json"
UA = "Wenmai-Shanhe/2.0 (course project; local demo)"


def _norm(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[\s\u3000·,，。;；:：()（）\[\]【】]", "", s)
    return s


def _load_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _gazetteer() -> list[dict]:
    data = _load_json(GAZETTEER, {"places": []})
    return data.get("places", []) if isinstance(data, dict) else []


def _cache() -> dict:
    data = _load_json(CACHE, {})
    return data if isinstance(data, dict) else {}


def _find_local(name: str) -> dict | None:
    n = _norm(name)
    if not n:
        return None
    rows = _gazetteer()
    # 先主名精确，再别名；避免“会稽”被“绍兴”的别名抢先。
    for p in rows:
        if _norm(p.get("name", "")) == n:
            return {**p, "source": "gazetteer"}
    for p in rows:
        keys = list(p.get("aliases") or [])
        if any(_norm(k) == n for k in keys):
            return {**p, "source": "gazetteer"}
    variants = [n]
    for suffix in ("市", "县", "区", "镇", "村", "景区", "风景区"):
        if n.endswith(suffix) and len(n) > len(suffix) + 1:
            variants.append(n[: -len(suffix)])
    for p in rows:
        keys = [p.get("name", "")] + list(p.get("aliases") or [])
        if any(_norm(k) in variants for k in keys):
            return {**p, "source": "gazetteer"}
    return None


def _nominatim(name: str) -> dict | None:
    if os.environ.get("GEOCODER", "local").strip().lower() != "nominatim":
        return None
    q = urllib.parse.urlencode({
        "q": name, "format": "jsonv2", "limit": 1,
        "countrycodes": "cn", "accept-language": "zh-CN",
    })
    req = urllib.request.Request(
        "https://nominatim.openstreetmap.org/search?" + q,
        headers={"User-Agent": UA},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            rows = json.loads(r.read().decode("utf-8"))
        if not rows:
            return None
        row = rows[0]
        out = {
            "name": name, "lon": float(row["lon"]), "lat": float(row["lat"]),
            "modern": row.get("display_name", ""), "source": "nominatim",
        }
        c = _cache()
        c[name] = out
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
        return out
    except Exception:
        return None


def lookup(name: str) -> dict | None:
    """返回 {name, lon, lat, modern, source}；查不到返回 None。"""
    name = (name or "").strip()
    if not name:
        return None
    local = _find_local(name)
    if local:
        return local
    cached = _cache().get(name)
    if cached:
        return {**cached, "source": "nominatim-cache"}
    return _nominatim(name)


def lookup_many(names: list[str]) -> list[dict]:
    out = []
    seen = set()
    for n in names:
        n = (n or "").strip()
        if not n or n in seen:
            continue
        seen.add(n)
        g = lookup(n)
        if g:
            out.append(g)
    return out
