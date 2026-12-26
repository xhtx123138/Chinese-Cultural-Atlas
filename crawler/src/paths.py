# -*- coding: utf-8 -*-
"""运行路径：源码模式 vs PyInstaller 冻结模式。

- 源码：APP_HOME = crawler/；static 在 crawler/static；db/media/exports 在 crawler/。
- 冻结：APP_HOME = exe 所在目录；static 在 _MEIPASS/static；db/media/exports 在 exe 旁边。
- 如果 exe 目录不可写（例如放在 Program Files），自动退到 %LOCALAPPDATA%\\WenmaiCrawler。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
APP_HOME = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RESOURCE = Path(getattr(sys, "_MEIPASS", APP_HOME)) if FROZEN else APP_HOME
STATIC = RESOURCE / "static"


def _can_write(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except Exception:
        return False


def _fallback_home() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "WenmaiCrawler"


DATA_HOME = APP_HOME
if not _can_write(DATA_HOME):
    DATA_HOME = _fallback_home()
    DATA_HOME.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.environ.get("CRAWLER_DB", str(DATA_HOME / "crawler.db")))
MEDIA_DIR = Path(os.environ.get("CRAWLER_MEDIA", str(DATA_HOME / "media")))
EXPORT_DIR = Path(os.environ.get("CRAWLER_EXPORTS", str(DATA_HOME / "exports")))
LOG_PATH = DATA_HOME / "启动错误.log"

for d in (DB_PATH.parent, MEDIA_DIR, EXPORT_DIR):
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
