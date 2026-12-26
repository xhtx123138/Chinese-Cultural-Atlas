# -*- coding: utf-8 -*-
"""文脉采集台 · 本地 Web UI（零第三方依赖）。

启动：
    python app.py
然后打开 http://127.0.0.1:5100
"""
from __future__ import annotations

import base64
import hmac
import json
import mimetypes
import os
import re
import socket
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import clean
import db
import fetch
import geocode
import llm
import package
import pipeline
import score
import paths
import settings
from sources import SOURCES, get_source

STATIC = paths.STATIC
EXPORT_DIR = package.EXPORT_DIR
APP_VERSION = "2.0.0"
MAX_BODY = 4 * 1024 * 1024


def _setup_console() -> None:
    """UTF-8 控制台/重定向时避免中文乱码；cp936 控制台保持原样。"""
    if os.name != "nt":
        return
    try:
        import ctypes
        if ctypes.windll.kernel32.GetConsoleOutputCP() == 65001:
            for stream in (sys.stdout, sys.stderr):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except Exception:
                    pass
    except Exception:
        pass


_setup_console()


class AppServer(ThreadingHTTPServer):
    # Windows 的 SO_REUSEADDR 会允许两个进程绑同一端口，
    # 第二个实例既不报错也抢不到请求；关掉它才能自动换端口。
    allow_reuse_address = False
    daemon_threads = True


def _json(handler: BaseHTTPRequestHandler, obj, status: int = 200) -> None:
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def _err(handler: BaseHTTPRequestHandler, message: str, status: int = 400) -> None:
    _json(handler, {"ok": False, "error": message}, status)


def _read_json(handler: BaseHTTPRequestHandler) -> dict:
    n = int(handler.headers.get("Content-Length") or 0)
    if n <= 0:
        return {}
    if n > MAX_BODY:
        raise ValueError("请求体太大")
    raw = handler.rfile.read(n)
    return json.loads(raw.decode("utf-8"))


def _candidate_payload(cid: int) -> dict | None:
    c = db.get_candidate(cid)
    if not c:
        return None
    page = db.get_page(int(c.get("page_id") or 0)) or {}
    media = db.list_media(page_id=int(c.get("page_id") or 0))
    c["page"] = {k: page.get(k) for k in ("id", "url", "final_url", "site", "title",
                                          "author", "dynasty", "cleaned_text", "raw_text",
                                          "metadata", "images", "error")}
    c["media"] = media
    c["confidence_label"] = score.label(float(c.get("confidence") or 0))
    return c


def _rescore(cid: int, fields: dict | None = None) -> dict:
    c = db.get_candidate(cid)
    if not c:
        raise ValueError("候选不存在")
    if fields:
        db.update_candidate(cid, **fields)
        c = db.get_candidate(cid)
    page = db.get_page(int(c.get("page_id") or 0)) or {}
    cand = {
        "source_url": c.get("source_url") or page.get("final_url") or page.get("url"),
        "source_title": c.get("source_title") or page.get("title"),
        "name": c.get("name"),
        "quote": c.get("quote"),
        "author": c.get("author"),
        "dynasty": c.get("dynasty"),
        "locator": c.get("locator"),
    }
    rule, detail = score.rule_score(cand, page)
    ai = c.get("ai_score")
    conf = score.combine(rule, float(ai) if ai is not None else None)
    status = score.status_for(conf)
    edited = c.get("edited_json") or {}
    edited["rule"] = detail
    db.update_candidate(cid, rule_score=rule, confidence=conf, status=status, edited_json=edited)
    return db.get_candidate(cid) or c


def _manual_job(body: dict) -> str:
    text = (body.get("text") or "").strip()
    if not text:
        raise ValueError("手动录入需要正文")
    source_id = body.get("source") or "custom"
    topic = (body.get("topic") or "").strip()
    url = (body.get("url") or "").strip() or "manual://paste"
    title = (body.get("title") or "手动录入").strip()
    author = (body.get("author") or "").strip()
    dynasty = (body.get("dynasty") or "").strip()
    keyword = (body.get("keyword") or "").strip()
    job_id = "m" + uuid.uuid4().hex[:12]
    db.create_job(job_id, source_id, topic, {**body, "manual": True})
    db.update_job(job_id, status="running", progress=10)
    cleaned = clean.clean_text(text)
    page_id = db.add_page(
        job_id=job_id, url=url, final_url=url, site="手动粘贴", title=title,
        author=author, dynasty=dynasty, raw_html="", raw_text=text,
        cleaned_text=cleaned, metadata={"名称": title, "作者": author, "年代": dynasty},
        images=[], http_status=0, content_hash="",
    )
    page = {
        "id": page_id, "url": url, "site": "手动粘贴", "title": title, "author": author,
        "dynasty": dynasty, "raw_text": text, "cleaned_text": cleaned,
        "final_url": url, "metadata": {"名称": title, "作者": author, "年代": dynasty},
    }
    job = db.get_job(job_id) or {"id": job_id, "topic": topic}
    n = pipeline._build_candidates(
        job, page, page_id, keyword,
        bool(body.get("use_ai")), (body.get("subject") or "").strip(),
        (body.get("relation") or "").strip(), (body.get("object") or "").strip(), 0,
    )
    db.update_job(job_id, status="done", progress=100, finished_at=db.now())
    db.log_job(job_id, f"手动录入完成，候选 {n} 条")
    return job_id


class Handler(BaseHTTPRequestHandler):
    server_version = "CultureCrawler/" + APP_VERSION

    def _auth_ok(self) -> bool:
        """服务器部署时用 Basic Auth；本地不设环境变量就保持免登录。"""
        user = os.environ.get("CRAWLER_USER", "")
        password = os.environ.get("CRAWLER_PASSWORD", "")
        if not user:
            return True
        raw = self.headers.get("Authorization", "")
        if not raw.startswith("Basic "):
            return False
        try:
            got = base64.b64decode(raw[6:]).decode("utf-8", "replace")
            u, _, p = got.partition(":")
            return hmac.compare_digest(u, user) and hmac.compare_digest(p, password)
        except Exception:
            return False

    def _require_auth(self) -> bool:
        if self._auth_ok():
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Wenmai Crawler"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def log_message(self, fmt: str, *args) -> None:
        print("[crawler] " + (fmt % args))

    # ---------------- GET ----------------
    def do_GET(self) -> None:
        if not self._require_auth():
            return
        try:
            u = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(u.path)
            if path == "/" or path == "/index.html":
                return self._file(STATIC / "index.html")
            if path.startswith("/static/"):
                rel = path[len("/static/"):]
                target = (STATIC / rel).resolve()
                if not str(target).startswith(str(STATIC.resolve())) or not target.exists():
                    return _err(self, "文件不存在", 404)
                return self._file(target)
            if path.startswith("/media/"):
                rel = path[len("/media/"):]
                target = (pipeline.MEDIA_DIR / rel).resolve()
                if not str(target).startswith(str(pipeline.MEDIA_DIR.resolve())) or not target.exists():
                    return _err(self, "图片不存在", 404)
                return self._file(target)
            if path == "/api/health":
                return _json(self, {
                    "ok": True, "version": APP_VERSION, "db": str(db.DB_PATH),
                    "app_home": str(paths.APP_HOME), "data_home": str(paths.DATA_HOME),
                    "frozen": paths.FROZEN,
                    "static_ok": (paths.STATIC / "index.html").exists(),
                    "port": self.server.server_address[1],
                })
            if path == "/api/diagnostics":
                log = ""
                try:
                    if paths.LOG_PATH.exists():
                        log = paths.LOG_PATH.read_text(encoding="utf-8", errors="ignore")[-4000:]
                except Exception:
                    pass
                return _json(self, {
                    "ok": True, "app_home": str(paths.APP_HOME),
                    "data_home": str(paths.DATA_HOME), "db": str(db.DB_PATH),
                    "media": str(pipeline.MEDIA_DIR), "exports": str(package.EXPORT_DIR),
                    "frozen": paths.FROZEN,
                    "static": str(paths.STATIC),
                    "static_ok": (paths.STATIC / "index.html").exists(),
                    "log": log,
                })
            if path == "/api/sources":
                return _json(self, {"ok": True, "sources": SOURCES})
            if path == "/api/geocode":
                name = (urllib.parse.parse_qs(u.query).get("name") or [""])[0].strip()
                if not name:
                    return _err(self, "请提供 name")
                g = geocode.lookup(name)
                return _json(self, {"ok": True, "query": name, "found": bool(g), "result": g})
            if path == "/api/settings":
                return _json(self, {
                    "ok": True, "llm": llm.status(),
                    "settings": settings.public(),
                    "thresholds": {"auto_pass": score.AUTO_PASS, "high": score.HIGH},
                    "sources": SOURCES,
                })
            if path == "/api/stats":
                return _json(self, {"ok": True, "stats": db.stats()})
            if path == "/api/jobs":
                return _json(self, {"ok": True, "jobs": db.list_jobs()})
            m = re.fullmatch(r"/api/jobs/([\w\-]+)", path)
            if m:
                job = db.get_job(m.group(1))
                return _json(self, {"ok": True, "job": job}) if job else _err(self, "任务不存在", 404)
            if path == "/api/candidates":
                q = urllib.parse.parse_qs(u.query)
                status = (q.get("status") or [""])[0]
                topic = (q.get("topic") or [""])[0]
                try:
                    limit = int((q.get("limit") or ["300"])[0])
                except Exception:
                    limit = 300
                return _json(self, {"ok": True, "candidates": db.list_candidates(status, topic, limit)})
            m = re.fullmatch(r"/api/candidates/(\d+)", path)
            if m:
                payload = _candidate_payload(int(m.group(1)))
                return _json(self, {"ok": True, "candidate": payload}) if payload else _err(self, "候选不存在", 404)
            if path == "/api/exports":
                return _json(self, {"ok": True, "exports": db.list_exports()})
            m = re.fullmatch(r"/api/export/([^/]+\.zip)", path)
            if m:
                target = (EXPORT_DIR / m.group(1)).resolve()
                if not str(target).startswith(str(EXPORT_DIR.resolve())) or not target.exists():
                    return _err(self, "导出文件不存在", 404)
                return self._file(target, download=True)
            return _err(self, "未知接口", 404)
        except Exception as e:
            return _err(self, f"GET 失败：{e}", 500)

    def _file(self, path: Path, download: bool = False) -> None:
        if not path.exists() or not path.is_file():
            return _err(self, "文件不存在", 404)
        data = path.read_bytes()
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or ctype.endswith("javascript") else ""))
        self.send_header("Content-Length", str(len(data)))
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    # ---------------- POST ----------------
    def do_POST(self) -> None:
        if not self._require_auth():
            return
        try:
            u = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(u.path)
            body = _read_json(self)

            if path == "/api/crawl":
                source_id = body.get("source") or "custom"
                get_source(source_id)  # 校验
                job_id = "j" + uuid.uuid4().hex[:12]
                topic = (body.get("topic") or "").strip()
                db.create_job(job_id, source_id, topic, body)
                t = threading.Thread(target=pipeline.run_job, args=(job_id,), daemon=True)
                t.start()
                return _json(self, {"ok": True, "job_id": job_id})

            if path == "/api/settings":
                old_port = self.server.server_address[1]
                old_auto = float(score.AUTO_PASS)
                try:
                    data = settings.save(body or {})
                except Exception as e:
                    return _err(self, f"保存设置失败：{e}")
                changed = 0
                if abs(float(score.AUTO_PASS) - old_auto) > 1e-9:
                    changed = db.reclassify(score.AUTO_PASS)
                return _json(self, {
                    "ok": True, "settings": settings.public(), "llm": llm.status(),
                    "restart_required": int(data.get("port") or old_port) != int(old_port),
                    "reclassified": changed,
                    "message": "已保存。端口/浏览器开关的改动重启后生效；阈值、API key 和抓取设置立即生效。",
                })

            if path == "/api/settings/test_llm":
                if not llm.enabled():
                    return _err(self, "LLM 未启用：请先保存 API key 并勾选“启用 DeepSeek”")
                res = llm.analyze(
                    "永和九年，岁在癸丑，暮春之初，会于会稽山阴之兰亭，修禊事也。",
                    "《兰亭集序》与兰亭雅集有关",
                    "",
                )
                if not res:
                    return _err(self, "AI 调用失败（未返回结果）")
                if "error" in res:
                    return _err(self, "AI 调用失败：" + str(res["error"]))
                return _json(self, {"ok": True, "result": res})

            if path == "/api/settings/test_network":
                t0 = time.time()
                try:
                    r = fetch.http_get("https://zh.wikisource.org/w/api.php?action=query&meta=siteinfo&format=json")
                    return _json(self, {
                        "ok": True, "status": r.get("status"), "bytes": len(r.get("text") or ""),
                        "elapsed": round(time.time() - t0, 2),
                    })
                except Exception as e:
                    return _err(self, f"网络测试失败：{e}")

            if path == "/api/manual":
                job_id = _manual_job(body)
                return _json(self, {"ok": True, "job_id": job_id})

            m = re.fullmatch(r"/api/candidates/(\d+)/review", path)
            if m:
                cid = int(m.group(1))
                action = (body.get("action") or "").strip()
                reviewer = (body.get("reviewer") or "").strip()
                note = (body.get("note") or "").strip()
                if not reviewer:
                    return _err(self, "请填写复核人")
                if action not in ("approve", "reject"):
                    return _err(self, "action 只能是 approve/reject")
                c = db.get_candidate(cid)
                if not c:
                    return _err(self, "候选不存在", 404)
                if action == "reject" and not note:
                    return _err(self, "丢弃必须写原因（这也是数据质量记录）")
                if action == "approve":
                    data_status = "已核对" if (c.get("quote") or "").strip() else "待核对"
                    db.update_candidate(cid, status="approved", data_status=data_status,
                                        reviewer=reviewer, review_note=note,
                                        reviewed_at=db.now())
                else:
                    db.update_candidate(cid, status="rejected", data_status="存疑",
                                        reviewer=reviewer, review_note=note,
                                        reviewed_at=db.now())
                db.add_review(cid, action, reviewer, note)
                return _json(self, {"ok": True, "candidate": db.get_candidate(cid)})

            if path == "/api/candidates/batch_review":
                ids = body.get("ids") or []
                action = (body.get("action") or "").strip()
                reviewer = (body.get("reviewer") or "").strip()
                note = (body.get("note") or "").strip()
                if not isinstance(ids, list) or not ids:
                    return _err(self, "请选择至少一条候选")
                if not reviewer:
                    return _err(self, "请填写复核人（真名）")
                if action not in ("approve", "reject"):
                    return _err(self, "action 只能是 approve/reject")
                if action == "reject" and not note:
                    return _err(self, "批量驳回必须写原因")
                updated, skipped = 0, 0
                for raw in ids[:200]:
                    try:
                        cid = int(raw)
                    except Exception:
                        skipped += 1
                        continue
                    c = db.get_candidate(cid)
                    if not c or c.get("status") in ("approved", "rejected"):
                        skipped += 1
                        continue
                    if action == "approve":
                        ds = "已核对" if (c.get("quote") or "").strip() else "待核对"
                        db.update_candidate(cid, status="approved", data_status=ds,
                                            reviewer=reviewer, review_note=note,
                                            reviewed_at=db.now())
                    else:
                        db.update_candidate(cid, status="rejected", data_status="存疑",
                                            reviewer=reviewer, review_note=note,
                                            reviewed_at=db.now())
                    db.add_review(cid, action, reviewer, note)
                    updated += 1
                return _json(self, {"ok": True, "updated": updated, "skipped": skipped})

            m = re.fullmatch(r"/api/candidates/(\d+)/edit", path)
            if m:
                cid = int(m.group(1))
                allowed = {"name", "type", "subtype", "dynasty", "author", "relation",
                           "subject", "object", "quote", "quote_type", "source_title",
                           "source_url", "locator", "place_name", "place_lon", "place_lat",
                           "geo_source", "geo_status"}
                fields = {k: body.get(k) for k in allowed if k in body}
                for k in ("place_lon", "place_lat"):
                    if k in fields:
                        fields[k] = None if fields[k] in (None, "") else float(fields[k])
                if not fields:
                    return _err(self, "没有可保存的字段")
                c = _rescore(cid, fields)
                return _json(self, {"ok": True, "candidate": c})

            m = re.fullmatch(r"/api/candidates/(\d+)/ai", path)
            if m:
                cid = int(m.group(1))
                c = db.get_candidate(cid)
                if not c:
                    return _err(self, "候选不存在", 404)
                page = db.get_page(int(c.get("page_id") or 0)) or {}
                claim = f"{c.get('subject') or c.get('name')} {c.get('relation') or ''} {c.get('object') or ''}".strip()
                res = llm.analyze(c.get("quote") or "", claim, page.get("cleaned_text") or "")
                if not res:
                    return _err(self, "LLM 未启用/未配置 key，或调用失败")
                if "error" in res:
                    return _err(self, "LLM 调用失败：" + str(res["error"]))
                ai = res.get("confidence") if res.get("supports") else min(0.4, float(res.get("confidence") or 0))
                rule = float(c.get("rule_score") or 0)
                conf = score.combine(rule, ai)
                db.update_candidate(cid, ai_score=ai,
                                    ai_reason=f"{'支持' if res.get('supports') else '不支持'}：{res.get('reason','')}",
                                    confidence=conf, status=score.status_for(conf))
                return _json(self, {"ok": True, "candidate": db.get_candidate(cid), "ai": res})

            if path == "/api/ai/batch":
                limit = max(1, min(20, int(body.get("limit") or 5)))
                rows = [c for c in db.list_candidates("needs_human", limit=limit) if c.get("quote")]
                done = 0
                for c in rows:
                    page = db.get_page(int(c.get("page_id") or 0)) or {}
                    claim = f"{c.get('subject') or c.get('name')} {c.get('relation') or ''} {c.get('object') or ''}".strip()
                    res = llm.analyze(c.get("quote") or "", claim, page.get("cleaned_text") or "")
                    if not res or "error" in res:
                        continue
                    ai = res.get("confidence") if res.get("supports") else min(0.4, float(res.get("confidence") or 0))
                    rule = float(c.get("rule_score") or 0)
                    conf = score.combine(rule, ai)
                    db.update_candidate(c["id"], ai_score=ai,
                                        ai_reason=f"{'支持' if res.get('supports') else '不支持'}：{res.get('reason','')}",
                                        confidence=conf, status=score.status_for(conf))
                    done += 1
                return _json(self, {"ok": True, "done": done})

            if path == "/api/export":
                out = package.build_package(body.get("job_id") or "", body.get("topic") or "")
                counts = {}
                try:
                    import zipfile
                    with zipfile.ZipFile(out) as z:
                        counts = json.loads(z.read("manifest.json").decode("utf-8")).get("counts", {})
                except Exception:
                    pass
                return _json(self, {"ok": True, "file": out.name, "path": str(out),
                                    "counts": counts, "download": f"/api/export/{out.name}"})

            if path == "/api/import":
                zip_name = (body.get("zip") or "").strip()
                if not zip_name:
                    exports = db.list_exports(1)
                    if not exports:
                        return _err(self, "还没有导出包")
                    zip_name = Path(exports[0]["path"]).name
                zip_path = (EXPORT_DIR / zip_name).resolve()
                if not str(zip_path).startswith(str(EXPORT_DIR.resolve())) or not zip_path.exists():
                    return _err(self, "找不到导出包", 404)
                result = package.import_package(zip_path, body.get("base_url") or "", body.get("token") or "")
                return _json(self, {"ok": True, "result": result})

            return _err(self, "未知接口", 404)
        except Exception as e:
            return _err(self, f"POST 失败：{e}", 500)


def _fatal(title: str, detail: str = "") -> None:
    """启动失败：写日志、打印、尽量打开日志、保持窗口不闪退。"""
    text = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {title}\n{detail}\n"
    path = paths.LOG_PATH
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        path = Path.home() / "文脉采集台-启动错误.log"
        try:
            path.write_text(text, encoding="utf-8")
        except Exception:
            path = Path("启动错误.log")
    print(text, flush=True)
    print(f"日志：{path}", flush=True)
    print("请把这段日志发给组长；按回车退出。", flush=True)
    try:
        os.startfile(str(path))  # type: ignore[attr-defined]
    except Exception:
        pass
    try:
        input()
    except Exception:
        time.sleep(8)


def _try_server(host: str, preferred: int):
    """端口被占用时自动往后找，避免“127 打不开”。"""
    last = None
    for p in range(preferred, preferred + 20):
        try:
            return AppServer((host, p), Handler), p
        except OSError as e:
            last = e
    raise RuntimeError(f"端口 {preferred}–{preferred + 19} 都被占用：{last}")


def _run() -> None:
    if not (paths.STATIC / "index.html").exists():
        raise RuntimeError(
            "static/index.html 不存在，说明程序解压不完整。\n"
            "请重新解压 文脉采集台-Windows-x64.zip，保持 exe 和 _internal 文件夹在一起。"
        )
    db.init()
    host = os.environ.get("CRAWLER_HOST", "127.0.0.1")
    preferred = int(os.environ.get("CRAWLER_PORT", "5100"))
    srv, port = _try_server(host, preferred)
    url = f"http://{host}:{port}"
    print("=" * 64, flush=True)
    print("  文脉采集台 v" + APP_VERSION, flush=True)
    print(f"  打开：{url}", flush=True)
    if port != preferred:
        print(f"  提示：{preferred} 被占用，已自动改用 {port}", flush=True)
    print(f"  数据库：{db.DB_PATH}", flush=True)
    print(f"  程序目录：{paths.APP_HOME}", flush=True)
    print(f"  静态资源：{paths.STATIC}", flush=True)
    print(f"  LLM：{'已启用' if llm.enabled() else '未启用（设置 DEEPSEEK_API_KEY + LLM_ENABLED=1 可启用）'}", flush=True)
    print("  保持这个窗口打开；关掉窗口 = 停止服务。", flush=True)
    print("  Ctrl+C 停止", flush=True)
    print("=" * 64, flush=True)
    should_open = bool(settings._CACHE.get("open_browser", True))
    if os.environ.get("CRAWLER_OPEN") == "0":
        should_open = False
    if should_open:
        def _open():
            try:
                webbrowser.open(url)
            except Exception:
                print(f"浏览器没打开，请手动访问：{url}", flush=True)
        threading.Timer(1.2, _open).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止", flush=True)
    finally:
        srv.server_close()


def main() -> None:
    try:
        _run()
    except Exception:
        _fatal("文脉采集台启动失败", traceback.format_exc())


if __name__ == "__main__":
    main()

