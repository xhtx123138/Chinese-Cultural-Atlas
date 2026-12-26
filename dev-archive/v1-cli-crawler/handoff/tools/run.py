# -*- coding: utf-8 -*-
"""统一入口。

  python run.py score   --data data/data.json
  python run.py quotes  --data data/data.json --topic 黄州
  python run.py quotes  --data data/data.json --only e0106 --pick 1 --apply
  python run.py fetch   --targets data/fetch-targets.json
  python run.py build   --inputs data/a.json data/b.json --out out/data.json
  python run.py check   --data out/data.json
  python run.py report  --data out/data.json --media data/media.json
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cg import core, score, quotes, fetch, build, report, verify, seed, review, queue, batch, reverse, tests, consistency


def main():
    ap = argparse.ArgumentParser(prog="cg", description="文化主题关联地图 · 数据工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("score", help="P1 算置信度、分档、排队")
    p.add_argument("--data", required=True)
    p.add_argument("--out", default="out")
    p.add_argument("--verify", default="", help="回查结果 out/verify.json")

    p = sub.add_parser("verify", help="引文回查（子串匹配 + 页面判断）")
    p.add_argument("--data", required=True)
    p.add_argument("--out", default="out")
    p.add_argument("--apply", action="store_true", help="把清洗后的引文写回")

    p = sub.add_parser("seed", help="种子 JSON → 数据片段（分配 id）")
    p.add_argument("--seed", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--existing", nargs="*", default=[])

    p = sub.add_parser("consistency", help="跨主题节点一致性检查")
    p.add_argument("--data", required=True)
    p.add_argument("--apply", action="store_true", help="用最全的那条补空字段")
    p.add_argument("--md", default="out/consistency.md")

    p = sub.add_parser("selftest", help="离线自测：不联网，验证解析器")

    p = sub.add_parser("reverse", help="反查：输入地名，倒推节点和边")
    p.add_argument("--places", required=True, help="逗号分隔")
    p.add_argument("--out", default="out/reverse.json")
    p.add_argument("--sy", type=int, default=6, help="搜韵取几条")
    p.add_argument("--ws", type=int, default=4, help="维基文库取几条")

    p = sub.add_parser("batch", help="批量续跑：按主题补引文，断点续跑")
    p.add_argument("--data", required=True)
    p.add_argument("--progress", default="out/progress.json")
    p.add_argument("--topics", default="", help="逗号分隔，留空=全部")
    p.add_argument("--retry-failed", action="store_true")
    p.add_argument("--pick", type=int, default=1)

    p = sub.add_parser("queue", help="出复核队列（A 必审 / B 待补）")
    p.add_argument("--data", required=True)
    p.add_argument("--verify", default="")
    p.add_argument("--out", default="out/review-queue.json")

    p = sub.add_parser("review", help="把 review.json 套回 data")
    p.add_argument("--data", required=True)
    p.add_argument("--review", required=True)
    p.add_argument("--out", default="")

    p = sub.add_parser("quotes", help="补引文（从维基文库原文找句子）")
    p.add_argument("--data", required=True)
    p.add_argument("--out", default="out")
    p.add_argument("--topic", default="")
    p.add_argument("--only", default="")
    p.add_argument("--pick", type=int, default=0)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--page", default="", help="人工指定维基文库页面名")
    p.add_argument("--dry-run", action="store_true", default=True)

    p = sub.add_parser("fetch", help="P2 按 targets.json 抓条目页")
    p.add_argument("--targets", required=True)
    p.add_argument("--out", default="out")
    p.add_argument("--data", default="", help="可选：抓完后直接回填到这个 data.json")

    p = sub.add_parser("build", help="P3 合并多个数据文件")
    p.add_argument("--inputs", nargs="+", required=True)
    p.add_argument("--out", default="out/data.json")
    p.add_argument("--incremental", action="store_true")

    p = sub.add_parser("check", help="格式校验")
    p.add_argument("--data", required=True)

    p = sub.add_parser("report", help="统计报告")
    p.add_argument("--data", required=True)
    p.add_argument("--media", default="")
    p.add_argument("--out", default="out/report.md")

    a = ap.parse_args()
    os.makedirs("out", exist_ok=True)

    if a.cmd == "score":
        score.run(a.data, a.out, a.verify)
    elif a.cmd == "verify":
        verify.run(a.data, a.out, a.apply)
    elif a.cmd == "seed":
        seed.run(a.seed, a.out, a.existing)
    elif a.cmd == "consistency":
        consistency.run(a.data, a.apply, a.md)
    elif a.cmd == "selftest":
        ok = tests.run()
        raise SystemExit(0 if ok else 1)
    elif a.cmd == "reverse":
        pl = [x.strip() for x in a.places.split(",") if x.strip()]
        reverse.run(pl, a.out, a.sy, a.ws)
    elif a.cmd == "batch":
        only = [x.strip() for x in a.topics.split(",") if x.strip()] if a.topics else None
        batch.run(a.data, a.progress, only, a.retry_failed, a.pick)
    elif a.cmd == "queue":
        queue.run(a.data, a.verify, a.out)
    elif a.cmd == "review":
        review.run(a.data, a.review, a.out)
    elif a.cmd == "quotes":
        quotes.run(a.data, a.out, a.only, a.topic, not a.apply, a.pick, a.apply, a.page)
    elif a.cmd == "fetch":
        cands, fails = fetch.run(a.targets, a.out)
        if getattr(a, "data", ""):
            fetch.apply(f"{a.out}/fetch-candidates.json", a.data)
    elif a.cmd == "build":
        build.run(a.inputs, a.out, a.incremental)
    elif a.cmd == "check":
        d = core.load(a.data)
        errs, warns = core.validate(d)
        for w in warns:
            print("警告:", w)
        for e in errs:
            print("错误:", e)
        n, ed = len(d.get("nodes") or []), len(d.get("edges") or [])
        print(f"\n主题 {len(d.get('topics') or [])} · 节点 {n} · 边 {ed}")
        print("通过：0 条错误" if not errs else f"不通过：{len(errs)} 条错误")
        sys.exit(1 if errs else 0)
    elif a.cmd == "report":
        report.run(a.data, a.media, a.out)


if __name__ == "__main__":
    main()
