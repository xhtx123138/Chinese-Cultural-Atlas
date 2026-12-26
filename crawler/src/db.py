# -*- coding: utf-8 -*-
"""SQLite 存储层：采集任务、页面、候选、图片、复核、导出。

只用标准库，数据库文件默认在 crawler/crawler.db，可用 CRAWLER_DB 覆盖。
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable

import paths

BASE_DIR = paths.APP_HOME
DB_PATH = paths.DB_PATH

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS jobs (
    id          TEXT PRIMARY KEY,
    source_id   TEXT NOT NULL,
    topic       TEXT NOT NULL DEFAULT '',
    inputs      TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'queued',  -- queued/running/done/error
    progress    INTEGER NOT NULL DEFAULT 0,
    log         TEXT NOT NULL DEFAULT '',
    error       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    finished_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS pages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id      TEXT NOT NULL,
    url         TEXT NOT NULL,
    final_url   TEXT NOT NULL DEFAULT '',
    site        TEXT NOT NULL DEFAULT '',
    title       TEXT NOT NULL DEFAULT '',
    author      TEXT NOT NULL DEFAULT '',
    dynasty     TEXT NOT NULL DEFAULT '',
    raw_html    TEXT NOT NULL DEFAULT '',
    raw_text    TEXT NOT NULL DEFAULT '',
    cleaned_text TEXT NOT NULL DEFAULT '',
    metadata    TEXT NOT NULL DEFAULT '{}',
    images      TEXT NOT NULL DEFAULT '[]',
    http_status INTEGER NOT NULL DEFAULT 0,
    content_hash TEXT NOT NULL DEFAULT '',
    error       TEXT NOT NULL DEFAULT '',
    fetched_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS candidates (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id      TEXT NOT NULL,
    page_id     INTEGER NOT NULL,
    topic       TEXT NOT NULL DEFAULT '',
    kind        TEXT NOT NULL DEFAULT 'node',   -- node/edge/evidence/media
    name        TEXT NOT NULL DEFAULT '',
    type        TEXT NOT NULL DEFAULT '',
    subtype     TEXT NOT NULL DEFAULT '',
    dynasty     TEXT NOT NULL DEFAULT '',
    author      TEXT NOT NULL DEFAULT '',
    relation    TEXT NOT NULL DEFAULT '',
    source_name TEXT NOT NULL DEFAULT '',
    source_title TEXT NOT NULL DEFAULT '',
    source_url  TEXT NOT NULL DEFAULT '',
    locator     TEXT NOT NULL DEFAULT '',
    place_name  TEXT NOT NULL DEFAULT '',
    place_lon   REAL,
    place_lat   REAL,
    geo_source  TEXT NOT NULL DEFAULT '',
    geo_status  TEXT NOT NULL DEFAULT '',
    quote       TEXT NOT NULL DEFAULT '',
    quote_type  TEXT NOT NULL DEFAULT '原文',
    subject     TEXT NOT NULL DEFAULT '',
    object      TEXT NOT NULL DEFAULT '',
    confidence  REAL NOT NULL DEFAULT 0,
    rule_score  REAL NOT NULL DEFAULT 0,
    ai_score    REAL,
    ai_reason   TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'needs_human', -- auto_pass/needs_human/approved/rejected
    data_status TEXT NOT NULL DEFAULT '待核对',
    reviewer    TEXT NOT NULL DEFAULT '',
    review_note TEXT NOT NULL DEFAULT '',
    edited_json TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL,
    reviewed_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS media (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id      TEXT NOT NULL,
    candidate_id INTEGER,
    page_id     INTEGER NOT NULL,
    url         TEXT NOT NULL,
    page_url    TEXT NOT NULL DEFAULT '',
    local_path  TEXT NOT NULL DEFAULT '',
    mime        TEXT NOT NULL DEFAULT '',
    bytes       INTEGER NOT NULL DEFAULT 0,
    license     TEXT NOT NULL DEFAULT '',
    credit      TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'downloaded', -- downloaded/failed
    hash        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id INTEGER NOT NULL,
    action      TEXT NOT NULL,
    reviewer    TEXT NOT NULL DEFAULT '',
    note        TEXT NOT NULL DEFAULT '',
    at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exports (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    path        TEXT NOT NULL,
    counts      TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);
"""


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # 轻量迁移：旧库没有新列时补上，避免用户升级后报错。
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(candidates)").fetchall()}
        for col, ddl in (
            ("dynasty", "ALTER TABLE candidates ADD COLUMN dynasty TEXT NOT NULL DEFAULT ''"),
            ("author", "ALTER TABLE candidates ADD COLUMN author TEXT NOT NULL DEFAULT ''"),
            ("place_name", "ALTER TABLE candidates ADD COLUMN place_name TEXT NOT NULL DEFAULT ''"),
            ("place_lon", "ALTER TABLE candidates ADD COLUMN place_lon REAL"),
            ("place_lat", "ALTER TABLE candidates ADD COLUMN place_lat REAL"),
            ("geo_source", "ALTER TABLE candidates ADD COLUMN geo_source TEXT NOT NULL DEFAULT ''"),
            ("geo_status", "ALTER TABLE candidates ADD COLUMN geo_status TEXT NOT NULL DEFAULT ''"),
        ):
            if col not in cols:
                conn.execute(ddl)


def _json_loads(s: str, default: Any) -> Any:
    try:
        return json.loads(s) if s else default
    except Exception:
        return default


def create_job(job_id: str, source_id: str, topic: str, inputs: dict) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO jobs(id,source_id,topic,inputs,status,progress,log,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (job_id, source_id, topic, json.dumps(inputs, ensure_ascii=False),
             "queued", 0, "", now()),
        )


def update_job(job_id: str, **fields: Any) -> None:
    if not fields:
        return
    keys = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [job_id]
    with connect() as conn:
        conn.execute(f"UPDATE jobs SET {keys} WHERE id=?", vals)


def log_job(job_id: str, line: str) -> None:
    stamp = time.strftime("%H:%M:%S")
    with connect() as conn:
        row = conn.execute("SELECT log FROM jobs WHERE id=?", (job_id,)).fetchone()
        old = (row["log"] if row else "") or ""
        conn.execute("UPDATE jobs SET log=? WHERE id=?",
                     ((old + f"[{stamp}] {line}\n")[-30000:], job_id))


def get_job(job_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["inputs"] = _json_loads(d.get("inputs", "{}"), {})
    return d


def list_jobs(limit: int = 30) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["inputs"] = _json_loads(d.get("inputs", "{}"), {})
        out.append(d)
    return out


def add_page(job_id: str, url: str, final_url: str, site: str, title: str,
             author: str, dynasty: str, raw_html: str, raw_text: str,
             cleaned_text: str, metadata: dict, images: list, http_status: int,
             content_hash: str, error: str = "") -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO pages(job_id,url,final_url,site,title,author,dynasty,raw_html,raw_text,"
            "cleaned_text,metadata,images,http_status,content_hash,error,fetched_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (job_id, url, final_url, site, title, author, dynasty, raw_html[:200000],
             raw_text[:500000], cleaned_text[:500000], json.dumps(metadata, ensure_ascii=False),
             json.dumps(images, ensure_ascii=False), http_status, content_hash, error, now()),
        )
        return int(cur.lastrowid)


def get_page(page_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM pages WHERE id=?", (page_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["metadata"] = _json_loads(d.get("metadata", "{}"), {})
    d["images"] = _json_loads(d.get("images", "[]"), [])
    return d


def add_candidate(**kw: Any) -> int:
    fields = ["job_id", "page_id", "topic", "kind", "name", "type", "subtype", "dynasty",
              "author", "relation", "source_name", "source_title", "source_url", "locator",
              "place_name", "place_lon", "place_lat", "geo_source", "geo_status",
              "quote", "quote_type", "subject", "object", "confidence", "rule_score",
              "ai_score", "ai_reason", "status", "data_status", "edited_json"]
    vals = [kw.get(f, "" if f not in ("page_id",) else 0) for f in fields]
    # 数字字段
    for idx, f in enumerate(fields):
        if f in ("page_id",):
            vals[idx] = int(kw.get(f, 0) or 0)
        elif f in ("confidence", "rule_score"):
            vals[idx] = float(kw.get(f, 0) or 0)
        elif f in ("place_lon", "place_lat"):
            v = kw.get(f)
            vals[idx] = None if v is None or v == "" else float(v)
        elif f == "ai_score":
            vals[idx] = None if kw.get(f) is None else float(kw.get(f))
        elif f == "edited_json":
            vals[idx] = json.dumps(kw.get(f, {}) or {}, ensure_ascii=False)
    with connect() as conn:
        cur = conn.execute(
            f"INSERT INTO candidates({','.join(fields)},created_at) VALUES({','.join(['?']*len(fields))},?)",
            vals + [now()],
        )
        return int(cur.lastrowid)


def list_candidates(status: str = "", topic: str = "", limit: int = 300) -> list[dict]:
    sql = "SELECT * FROM candidates WHERE 1=1"
    args: list[Any] = []
    if status:
        sql += " AND status=?"
        args.append(status)
    if topic:
        sql += " AND topic=?"
        args.append(topic)
    sql += " ORDER BY confidence ASC, id DESC LIMIT ?"
    args.append(limit)
    with connect() as conn:
        rows = conn.execute(sql, args).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["edited_json"] = _json_loads(d.get("edited_json", "{}"), {})
        out.append(d)
    return out


def get_candidate(cid: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM candidates WHERE id=?", (cid,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["edited_json"] = _json_loads(d.get("edited_json", "{}"), {})
    return d


def update_candidate(cid: int, **fields: Any) -> None:
    if not fields:
        return
    if "edited_json" in fields and not isinstance(fields["edited_json"], str):
        fields["edited_json"] = json.dumps(fields["edited_json"], ensure_ascii=False)
    keys = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [cid]
    with connect() as conn:
        conn.execute(f"UPDATE candidates SET {keys} WHERE id=?", vals)


def add_review(cid: int, action: str, reviewer: str, note: str) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO reviews(candidate_id,action,reviewer,note,at) VALUES(?,?,?,?,?)",
                     (cid, action, reviewer, note, now()))


def reclassify(auto_pass: float) -> int:
    """阈值调整后，只重算尚未人工处理的候选；approved/rejected 不动。"""
    with connect() as conn:
        cur = conn.execute(
            "UPDATE candidates SET status=CASE WHEN confidence>=? THEN 'auto_pass' ELSE 'needs_human' END "
            "WHERE status IN ('auto_pass','needs_human')",
            (float(auto_pass),),
        )
        return int(cur.rowcount or 0)


def add_media(**kw: Any) -> int:
    fields = ["job_id", "candidate_id", "page_id", "url", "page_url", "local_path",
              "mime", "bytes", "license", "credit", "status", "hash"]
    vals = [kw.get(f, "") for f in fields]
    for i, f in enumerate(fields):
        if f in ("candidate_id", "page_id", "bytes"):
            vals[i] = int(kw.get(f, 0) or 0)
    with connect() as conn:
        cur = conn.execute(
            f"INSERT INTO media({','.join(fields)},created_at) VALUES({','.join(['?']*len(fields))},?)",
            vals + [now()],
        )
        return int(cur.lastrowid)


def list_media(job_id: str = "", page_id: int = 0) -> list[dict]:
    sql = "SELECT * FROM media WHERE 1=1"
    args: list[Any] = []
    if job_id:
        sql += " AND job_id=?"
        args.append(job_id)
    if page_id:
        sql += " AND page_id=?"
        args.append(page_id)
    with connect() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [dict(r) for r in rows]


def stats() -> dict:
    with connect() as conn:
        def one(sql: str, args: Iterable = ()) -> int:
            r = conn.execute(sql, tuple(args)).fetchone()
            return int(r[0]) if r else 0
        return {
            "jobs": one("SELECT COUNT(*) FROM jobs"),
            "pages": one("SELECT COUNT(*) FROM pages"),
            "candidates": one("SELECT COUNT(*) FROM candidates"),
            "auto_pass": one("SELECT COUNT(*) FROM candidates WHERE status='auto_pass'"),
            "needs_human": one("SELECT COUNT(*) FROM candidates WHERE status='needs_human'"),
            "approved": one("SELECT COUNT(*) FROM candidates WHERE status='approved'"),
            "rejected": one("SELECT COUNT(*) FROM candidates WHERE status='rejected'"),
            "media": one("SELECT COUNT(*) FROM media"),
        }


def add_export(path: str, counts: dict) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO exports(path,counts,created_at) VALUES(?,?,?)",
                     (path, json.dumps(counts, ensure_ascii=False), now()))


def list_exports(limit: int = 20) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM exports ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["counts"] = _json_loads(d.get("counts", "{}"), {})
        out.append(d)
    return out
