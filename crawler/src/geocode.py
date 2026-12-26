# -*- coding: utf-8 -*-
"""采集台地名 → 经纬度：本地库优先，未知地名可联网查（Nominatim）。"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

import paths

HERE = Path(__file__).resolve().parent
GAZETTEER = paths.RESOURCE / "geo_places.json"
CACHE = paths.DATA_HOME / "geo_cache.json"
UA = "Wenmai-Crawler/2.0 (course project)"
_ONLINE = os.environ.get("CRAWLER_GEOCODER", "nominatim").strip().lower() != "local"


def _norm(s: str) -> str:
    s = (s or "").strip().lower()
    return re.sub(r"[\s\u3000·,，。;；:：()（）\[\]【】]", "", s)


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _local(name: str) -> dict | None:
    n = _norm(name)
    if not n:
        return None
    rows = _load(GAZETTEER, {"places": []}).get("places", [])
    for p in rows:
        if _norm(p.get("name", "")) == n:
            return {**p, "source": "gazetteer"}
    for p in rows:
        if any(_norm(k) == n for k in (p.get("aliases") or [])):
            return {**p, "source": "gazetteer"}
    variants = [n]
    for suffix in ("市", "县", "区", "镇", "村", "景区", "风景区"):
        if n.endswith(suffix) and len(n) > len(suffix) + 1:
            variants.append(n[: -len(suffix)])
    for p in rows:
        if any(_norm(k) in variants for k in [p.get("name", "")] + list(p.get("aliases") or [])):
            return {**p, "source": "gazetteer"}
    return None


def _online(name: str) -> dict | None:
    if not _ONLINE:
        return None
    q = urllib.parse.urlencode({"q": name, "format": "jsonv2", "limit": 1,
                                "countrycodes": "cn", "accept-language": "zh-CN"})
    req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + q,
                                 headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=7) as r:
            rows = json.loads(r.read().decode("utf-8"))
        if not rows:
            return None
        row = rows[0]
        out = {"name": name, "lon": float(row["lon"]), "lat": float(row["lat"]),
               "modern": row.get("display_name", ""), "source": "nominatim"}
        cache = _load(CACHE, {})
        cache[name] = out
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        return out
    except Exception:
        return None


def lookup(name: str) -> dict | None:
    name = (name or "").strip()
    if not name:
        return None
    g = _local(name)
    if g:
        return g
    cache = _load(CACHE, {})
    if isinstance(cache, dict) and cache.get(name):
        return {**cache[name], "source": "nominatim-cache"}
    return _online(name)
