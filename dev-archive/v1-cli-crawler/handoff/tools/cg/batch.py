# -*- coding: utf-8 -*-
"""批量续跑：按主题逐个跑 quotes，进度落盘，断了能接着跑。

progress.json:
  {"version":1,"updated":"...","topics":{
     "兰亭":{"state":"done","ok":3,"no_page":0,"no_match":0,"at":"..."},
     "惠州":{"state":"failed","ok":0,"no_page":2,"no_match":2,"at":"..."}}}

state:
  done     有边补上引文
  skipped  这个主题没有需要补的边
  failed   一条也没补上（no_page / no_match 都有）
  error    跑的过程中抛异常
"""
import json, os, time
from .core import load, dump
from . import quotes


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def load_progress(path):
    if os.path.exists(path):
        try:
            return load(path)
        except Exception:
            pass
    return {"version": 1, "updated": "", "topics": {}}


def topics_of(data):
    return [t["name"] for t in (data.get("topics") or [])]


def pending(topic, prog, retry_failed=False):
    st = (prog["topics"].get(topic) or {}).get("state")
    if st == "done" or st == "skipped":
        return False
    if st in ("failed", "error"):
        return retry_failed
    return True


def run(data_path, progress_path="out/progress.json", only_topics=None,
        retry_failed=False, pick=1):
    d = load(data_path)
    prog = load_progress(progress_path)
    all_topics = topics_of(d)
    targets = [t for t in all_topics if not only_topics or t in only_topics]
    todo = [t for t in targets if pending(t, prog, retry_failed)]

    print(f"主题 {len(targets)} 个，待跑 {len(todo)} 个"
          + ("（含重试失败）" if retry_failed else ""))
    if not todo:
        print("没有要跑的；加 --retry-failed 重试失败的，或换数据文件")
        return prog

    done = skipped = failed = errored = 0
    for i, t in enumerate(todo, 1):
        print(f"\n[{i}/{len(todo)}] {t} …")
        try:
            ok, no_page, no_match = quotes.run(
                data_path, os.path.dirname(progress_path) or "out",
                only="", topic=t, dry_run=False, pick=pick, apply=True)
        except Exception as ex:
            prog["topics"][t] = {"state": "error", "error": str(ex), "at": now()}
            errored += 1
            print(f"  [异常] {t}: {ex}")
        else:
            if ok > 0:
                st = "done"
                done += 1
            elif no_page == 0 and no_match == 0:
                st = "skipped"
                skipped += 1
            else:
                st = "failed"
                failed += 1
            prog["topics"][t] = {"state": st, "ok": ok, "no_page": no_page,
                                 "no_match": no_match, "at": now()}
            print(f"  -> {st}（补上 {ok}，无页面 {no_page}，无可用句 {no_match}）")
        prog["updated"] = now()
        dump(prog, progress_path)          # 每个主题落一次盘，断了不丢

    print(f"\n本轮：done {done}，skipped {skipped}，failed {failed}，error {errored}")
    print(f"进度已写 {progress_path}")
    left = [t for t in all_topics if pending(t, prog, False)]
    bad = [t for t in all_topics
           if (prog["topics"].get(t) or {}).get("state") in ("failed", "error")]
    print(f"剩余待跑：{len(left)}；失败待重试：{len(bad)}"
          + (f"（{', '.join(bad[:6])}）" if bad else ""))
    print("重试命令：run.py batch --data <file> --retry-failed")
    return prog
