# -*- coding: utf-8 -*-
"""把 data/ui/*.json 同步到 frontend/src/data（Vite 开发时会自动 HMR）。

用法：
    python tools/sync_frontend_data.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "ui"
DST = ROOT / "frontend" / "src" / "data"

FILES = ["entries.json", "places.json", "relations.json", "topics.json", "facets.json"]


def main() -> None:
    DST.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        src = SRC / name
        if not src.exists():
            raise SystemExit(f"缺少 {src}")
        shutil.copy2(src, DST / name)
        print(f"sync {name}")
    print(f"done -> {DST}")


if __name__ == "__main__":
    main()
