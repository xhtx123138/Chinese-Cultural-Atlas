课题 8 · 数据交付包 v2
=====================

给谁：组长（交给 Codex 做汇总和网页）
日期：2026-10-18

包内四个部分
------------
docs/     三份说明
  · 给Codex的任务说明.md     ← 让 Codex 先读这个
  · 数据字典.md              ← 字段含义、校验规则、旁路 JSON 格式
  · 契约变更与已知限制.md    ← 和原文档不一样的地方（必读）
data/     三份数据（4 位 id，可直接 import）
  · data-3topics.json        3 主题 / 70 节点 / 68 边
  · data-tiers-6topics.json  6 主题 / 32 / 27（演示用）
  · data-黄鹤楼.json         单主题 / 5 / 4
tools/    数据工具（离线，不要塞进 backend）
samples/  verify.json / review-queue.json / media.json 样例

三句话交接
----------
1. 数据是「初稿」：已核对 0 条，引文覆盖率 24%，别当成已完成。
2. id 当前 4 位，兼容原契约；扩到 400 主题时切 5 位（改动点见契约变更文档）。
3. 数据里的「待核对」= 界面上的「未审核」，文案前端换，枚举不动。

验收
----
python import_data.py --file data/data-3topics.json --dry-run   # 0 错误
curl "127.0.0.1:5000/api/graph?topic=兰亭"                       # code:0
