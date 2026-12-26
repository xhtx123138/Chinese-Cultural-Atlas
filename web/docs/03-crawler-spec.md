# 采集程序 v2（crawler）

> **V3 交付包说明**：采集程序已单独放在 `..\..\01-采集程序\`（含源码、exe、使用说明）；本目录不再包含 `crawler/`。
> 代码：`..\..\01-采集程序\src\`　·　使用说明：`..\..\01-采集程序\使用说明.md`
> 定位：**本地数据准备工具**，不是网站后端；零第三方依赖（Python 3.10+ 标准库）。

---

## 1. 它解决什么问题

旧工具只有 CLI，且有三个真 bug：

1. `run.py fetch` 引用不存在的 `a.data`，一跑就 `AttributeError`；
2. `fetch` 的 targets 为空时，`tg.get("targets") or tg` 把 dict 当 list 遍历，崩；
3. `score.py` 把“有引文但没回查”算成 `E=1.0`，导致 29 条“免审”但 0 条已核对。

v2 采集台把流程做成一个本地 Web UI：

```
选来源 → 填 URL/关键词 → 抓取 → 抽取/清洗 → 规则置信度 →（可选）DeepSeek → 人工复核 → 打包 → 导入网站
```

旧 CLI 的 bug 已修，并加了回归测试；旧工具保留作“批量/脚本”入口。

---

## 2. 页面

| 页签 | 做什么 |
|---|---|
| ① 采集 | 来源下拉（10 个写死站点 + 自定义）；URL 或关键词；主题；抓取数量；下载图片；可选“主体—关系—客体” |
| ② 候选 | 每条候选的置信度、状态、来源、引文；点开可改字段 |
| ③ 复核 | `<0.60` 必须人工；`≥0.60` 机器通过但仍是“待核对”；点“通过”才写“已核对” |
| ④ 导出/导入 | 生成 zip；填网站地址 + `IMPORT_TOKEN`，POST 到 `/api/import/package` |
| ⑤ 设置 | LLM 状态、阈值、来源说明 |

手动粘贴是正式兜底：反爬/登录/JS 页面抓不到时，把正文粘进来，走同一套清洗/评分/复核/导出。

---

## 3. 抓取与清洗

- **来源写死**：维基文库、搜韵、ctext、中华珍宝馆、故宫数字文物库、国图古籍库、识典古籍、书格、维基共享资源、自定义。
- **HTTP**：带 UA、按站点限速（搜韵 4s、维基 1s、共享资源 1.5s）、超时 20s、单页 5MB、单图 8MB、429 退避。
- **robots**：默认 `CRAWLER_RESPECT_ROBOTS=0`（否则维基 API 会被 robots 拒绝）；程序低频、带 UA、仅课程演示。要严格遵守设 `1`。
- **抽取**：标题/作者/朝代/正文/元数据/图片；去掉 nav/header/footer/script/style/编辑链接/模板；维基竖排/横排两版做近似去重。
- **清洗**：去 `{{模板}}`、`<ref>`、`[[File:]]`、`==标题==`、脚注、样板行；按句切；繁简常用字表转换。
- **失败**：明确提示“抽不到正文/HTTP 403/robots 不允许”，不假装成功；可手动粘贴。

---

## 4. 置信度

规则分（0–1）：

| 因子 | 权重 | 判据 |
|---|---|---|
| 来源深度 | 0.25 | 条目页 1.0 / 较深路径 0.8 / 浅路径 0.6 / 库主页 0.3 |
| 引文命中 | 0.35 | 精确 1.0 / 归一化 0.85 / 模糊 0.55 / 无 0 |
| 元数据 | 0.15 | 标题/作者/朝代/位置，最多 4 项 |
| 交叉来源 | 0.15 | 同一句在本库其它页面出现过 |
| 图片 | 0.10 | 至少成功下载 1 张 |

综合：`confidence = 0.70×rule + 0.30×ai`（没有 AI 时等于 rule）。

- `≥0.60`：机器通过（`status=auto_pass`，`data_status=待核对`）
- `<0.60`：必须人工（`needs_human`）
- 人工通过：`approved` + `data_status=已核对` + `reviewer/reviewed_at`

> 机器不签字；“机器通过”只表示“可以少看几眼”，不是“已核对”。

---

## 5. DeepSeek 辅助

- 端点 `https://api.deepseek.com/chat/completions`，模型 `deepseek-chat`，超时 25s，默认关。
- Prompt 只判断“原文是否支持待验证说法”，返回 `{supports, confidence, relation, reason}`。
- 不支持 → 置信度压到 ≤0.4；返回非法枚举 → 丢弃。
- 每天上限 50 次（`LLM_DAILY_LIMIT`）；不配 key / 调用失败 → 静默降级，不影响主流程。
- AI 只给建议；最终仍由人点“通过”。

---

## 6. 数据包

```
manifest.json     版本、数量、data_sha256、generated_at
data.json         topics/nodes/edges/evidence_list/media（legacy 结构）
review.json       每条候选的复核记录（approve/reject/reviewer/note）
media/            图片
README.txt        导入说明
```

导入端点：`POST /api/import/package`，`Content-Type: application/zip`，`X-Import-Token`。详见 `02-接口契约-v2.md` 第 4 节。

---

## 7. 实测记录（2026-10-19）

| 项目 | 结果 |
|---|---|
| `python run.py selftest`（旧 CLI） | 29/29 通过（在 26 项基础上新增 3 条回归：空 targets、未回查引文=0.6、已回查=1.0） |
| 旧 CLI `check` | 138 条 0 错误 |
| 旧 CLI `score` | 修复后：免审 20 / 待审 58 / 高风险 60 / 删除 0（不再是 29 条虚高） |
| 旧 CLI `queue` | 68 条：A 必审 16 / B 待补 52 |
| 新采集台：维基文库搜“兰亭集序” | 抓到正文 1206 字，5 条候选，1 张图；置信度 0.698–0.85 |
| 新采集台：手动粘贴《兰亭集序》 | 2 条候选，0.75，auto_pass |
| 新采集台：导出 | 2 节点 / 1 边 / 3 条证据 / 1 张图；无自环 |
| 新采集台：离线冒烟 | `tests/test_smoke.py` 通过 |

---

## 8. 已知限制

1. 不是通用爬虫：`fetch` 只解析已知 URL，不做站内搜索；ctext/国图/故宫部分页面要登录或 JS，需手动粘贴。
2. 实体识别是标题/关键词/正则，不保证准确；复核页要人工改类型/关系。
3. 繁简只覆盖课题常用字；生僻异体可能匹配不上。
4. 图片 `license/credit` 默认“待确认”，导出前必须人工补。
5. 网站导入端点要后端实现；采集台只负责发 zip。
6. `crawler.db`、`media/`、`exports/` 不进 git。

---

## 9. 目录

```
crawler/
├── app.py          HTTP 服务 + 路由
├── db.py           SQLite（jobs/pages/candidates/media/reviews/exports）
├── sources.py      写死的来源清单 + URL 校验
├── fetch.py        HTTP/限速/robots/图片下载
├── extract.py      HTML 抽取（标题/正文/元数据/图片）
├── clean.py        清洗/切句/类型/关系/繁简
├── score.py        规则置信度
├── llm.py          DeepSeek
├── pipeline.py     搜索→抓取→候选
├── package.py      导出 zip / 导入客户端
├── static/         本地 UI（原生 HTML/CSS/JS）
├── tests/          离线冒烟
├── start.bat       Windows 双击启动
├── README.md       使用说明
└── requirements.txt（空：无第三方依赖）
```
