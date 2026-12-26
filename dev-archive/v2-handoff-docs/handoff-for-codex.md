# 交接文档 · 给 Codex

> **2026-10-19 V3 更新**：网页生产后端、`/admin` 导入、前端 API 取数、Nginx/systemd 部署已完成并测试；原 P0-1～P0-5 不再需要重做。
> 当前只剩 P1（图算法、纠错审核、候选池）可选。以 `02-统一产物-V2/backend/README.md`、`deploy/README.md`、`网页交付说明.md` 为准。

> 项目：课题 8「文化主题关联地图」· 目标：挑战层
> 交付形态：V3 文件夹
> 你的工作目录：`02-统一产物-V2/`（主工程）
> 采集程序：`01-采集程序/`（**已经编译好，不要重写、不要合并进后端**）
> 任务清单：`03-交接文档/任务清单.md`（按 P0 → P1 → P2）
> 版本：V3 / 2026-10-19

---

## 0. 一句话

**在现有 React「文脉山河」前端与 141 条 V2 数据之上，补一个正式的 Flask + SQLite 后端：保留 16 个 legacy 接口，新增 7 个 `/api/ui/*` 和 `POST /api/import/package`，让采集台导出的 zip 能导入、前端能看到新数据；不要重做前端视觉，不要重写采集台，不要伪造“已核对”。**

---

## 1. 你拿到的是什么

```
课题V3/
├── 01-采集程序/
│   ├── src/                  ← 采集台源码（Python 标准库，已修 3 个 bug）
│   ├── dist/文脉采集台/       ← 编译好的 Windows exe + _internal
│   ├── 文脉采集台-Windows-x64.zip
│   ├── 启动采集台.bat
│   ├── 使用说明.md
│   └── README / 源码运行.bat / 重新编译.bat
├── 02-统一产物-V2/           ← 你的主工程
│   ├── AGENTS.md             ← 总纲（先读）
│   ├── docs/00～06           ← 7 份 v2 文档（数据/接口/采集/后端/前端/部署）
│   ├── data/
│   │   ├── data-3topics.v2.json   ← 141 条（72 节点 + 69 边）
│   │   └── ui/{entries,places,relations,topics,facets}.json
│   ├── tools/build_ui_data.py     ← legacy → UI 数据
│   ├── frontend/             ← React 18 + TS + Vite（源码 + dist）
│   └── backend/              ← 只有演示 server.py，正式 Flask 待你写
└── 03-交接文档/
    ├── 交接文档-给Codex.md    ← 本文件
    ├── 任务清单.md            ← P0/P1/P2
    └── 参考-旧V1/             ← 旧 16 接口/6 表 DDL，仅查 legacy 细节
```

**已经能跑的：**

- `frontend/`：`pnpm build` 通过；首页/搜索/词条/关系图/小地图/纠错入口，用静态数据。
- `backend/server.py`：零依赖演示后端；UI 7 接口 + package 导入 + 常用 legacy；**不是最终版**。
- `crawler/`：编译 exe 可双击运行；采集→清洗→置信度→DeepSeek→复核→zip→导入客户端。

**还没做的：**

- 正式 Flask + SQLite 的 16 个 legacy 接口、完整图算法、纠错审核、抓取候选池。
- 前端从“静态 JSON”切到 `/api/ui/*`（可选；不做也能演示，但导入后要重新 build）。
- Nginx 部署与真实 141 条上线。
- **0 条已核对**：这是人的任务，不是 Codex 的。

---

## 2. 先读什么（按顺序）

1. `02-统一产物-V2/AGENTS.md` — 总纲、硬约束、生成顺序。
2. `02-统一产物-V2/docs/01-数据契约-v2.md` — 字段、枚举、ID、状态、采集包。
3. `02-统一产物-V2/docs/02-接口契约-v2.md` — legacy 16 + UI 7 + package 导入。
4. `02-统一产物-V2/docs/04-后端与导入.md` — 表结构增量、UI 组装、导入算法。
5. `02-统一产物-V2/docs/05-前端-文脉山河.md` — 前端结构，改数据层时看。
6. `02-统一产物-V2/docs/06-部署与验收.md` — 最后验收。
7. `03-交接文档/任务清单.md` — 按 P0 做，不要跳。

**不要读/不要按它做：**

- `02-统一产物-V2/docs` 里没有旧 `frontend.md`（ECharts）和旧 `test.md`（数字是假的）；如看到旧文件，忽略。
- `01-采集程序/src/` 是独立工具，不要合并进 `backend/`。
- `03-交接文档/参考-旧V1/` 只用于查 legacy 细节，冲突以 v2 契约为准。

---

## 3. 不可违反的硬约束

### 3.1 技术栈

- 前端：React 18 + TypeScript + Vite + `d3-geo`；**不要**换回 ECharts/纯 HTML，不要加 Ant Design/Tailwind。
- 后端：Python 3.10+ + Flask 3 + SQLite；依赖只允许 `Flask==3.0.3`、`flask-cors==4.0.1`、`requests==2.32.3`、`networkx==3.3`。
- 采集台：Python 标准库；**不要**给它加第三方依赖，也不要重写。

### 3.2 数据/接口

- 数据唯一源：`data/data-3topics.v2.json`，**141 条（72+69）**，4 位 ID。
- 禁止使用旧 5 位 `tools/data/data.json`（会整批导入失败）。
- 16 个 legacy 接口全部保留；新增 7 个 `/api/ui/*` + `POST /api/import/package`。
- 字段名/枚举/路径照 `docs/01`、`docs/02`；不许改名、不许加字段。
- 统一信封 `{code,message,data}`；业务错误 HTTP 200；`code` 0/1。
- `status=已核对`：边至少 1 条 evidence；节点至少深链接 + `source_title` + 3 分钟测试。
- 边标 `已核对` 时，同事务把该边 evidence 的 `verified` 置 1。
- `/api/edges` 接受可选 `origin`；`/api/auto_fetch` 默认 `limit=5`；`/api/candidates` 的 `use_llm` 默认 0。
- 采集包 `n9xxx/e9xxx` 导入时按“下一个空闲 4 位”重映射；默认 `待核对`；只有 `review.json` 人工 approved 才可 `已核对`。

### 3.3 不许做的事

1. **不许伪造“已核对”/60%**：现在 0 条；机器置信度不是签字。
2. **不许编数据/来源**：找不到就留空/存疑。
3. **不许重做前端视觉**：文脉山河的纸/墨/青绿/朱砂、地图、词条页布局已定；只改数据层/接口。
4. **不许把采集台塞进后端**；不许把 `crawler.db/media/exports` 提交。
5. **不许 `0.0.0.0` / `debug=True`**；不许把 `DEEPSEEK_API_KEY`/`IMPORT_TOKEN` 写进代码/文档/data.json。
6. **不许用 ORM/MySQL/Redis/Docker/torch/jieba**。
7. **不许把旧 `test.md` 的 192/67%/42/61 写进 PPT 或测试记录**。
8. **不许删演示后端 `server.py`**：可以保留作联调，正式代码另建 `app.py`/`database.py` 等。

---

## 4. 你要交付的东西（按任务清单 P0）

### P0-1 正式后端骨架

产出：`backend/schema.sql`、`database.py`、`config.py`、`models.py`、`app.py`。

- 6 张表：`topics/nodes/edges/evidence/corrections/fetch_candidates`；新增 `media` 表。
- 节点/证据的 v2 增列见 `docs/04` 第 2 节。
- `app.run(host="127.0.0.1", port=5000, debug=False)`。
- 验收：`python -m database --init` 成功；`/api/health` `code:0`。

### P0-2 导入 141 条

产出：`backend/import_data.py`、`backend/data.json`（由 `data/data-3topics.v2.json` 复制）。

- 校验：枚举、4 位 ID、悬空边、自环、重复边、已核对无证据。
- `--dry-run` 0 错误；正式导入后 `/api/stats` records=141。
- 验收：`/api/graph?topic=兰亭` 28 节点/28 边，无悬空边。

### P0-3 UI 7 接口

产出：`/api/ui/facets|search|entries/<id>|map/points|graph/<id>|places/<id>/entries|topics`。

- 返回 `Entry/PlacePoint/RelationEdge`，字段见 `docs/01` 第 5 节。
- 验收：`q=兰亭` total=28；`entries/n0002` 有 relations/places/sources；map 10 点；`graph/n0002?mode=ego` 有节点/边。

### P0-4 legacy P0 1–9

产出：topics/graph/evidence/corrections(POST/GET)/nodes/edges/import/auto_fetch。

- 细节见 `docs/02` 第 2 节 + `参考-旧V1/INTERFACE_CONTRACT-v1.md`。
- 验收：9 条 curl 全 `code:0`；标“已核对”无证据被拒；`/api/edges` 收 `origin`。

### P0-5 采集包导入

产出：`POST /api/import/package`（zip + `X-Import-Token`）。

- 校验 manifest/data；ID 重映射；默认待核对；media 复制；单事务。
- 验收：采集台导出的 zip 导入 `code:0`；新记录 `待核对`；无自环；重复导入跳过。

### P0-6 前端接 API（可选，但推荐）

- 现在 `frontend/src/data.ts` 直接用静态 JSON；改成 `/api/ui/*`，失败回退静态。
- 验收：首页/搜索/词条/图谱/小地图与静态版一致；导入后新词条可见。
- 若不做：答辩时说明“导入后需 `pnpm build`”；P0-5 仍可演示。

### P0-7 部署

- `pnpm build` → `frontend/dist`；Nginx root=`frontend/dist`；`/api/` 反代 5000；`try_files ... /index.html`。
- 验收：刷新 `/entry/n0002` 不 404；`/api/health` 通。

P1/P2 见 `任务清单.md`；P1 是挑战层加分，P0 不全绿不要开始。

---

## 5. 已知坑（先看，少返工）

1. **0 条已核对**：`/api/stats` 的 `verified=0` 是真实状态；不要为了让数字好看改状态。演示路径先核 10–15 条。
2. **5 类 vs 4 类**：文脉山河原稿 4 类；v2 为了不丢 5 个事件节点，加了“事件”第 5 类；`体裁` 用 `genre` 筛选。不要改回 4 类把事件丢掉，除非组长明确要求。
3. **静态/API 两套数据**：`frontend/src/data` 是构建时快照；接 API 后不要同时渲染两套。
4. **演示后端不是正式版**：`server.py` 直接读写 JSON、图算法简化；正式 Flask 要落 SQLite，接口形状不变。
5. **导入 ID**：采集包用 `n9xxx/e9xxx`；导入必须重映射，不能直接塞进 4 位表。
6. **地图底图**：`china.geo.json` 是 DataV 演示底图；上线前换标准地图并标注审图号。
7. **字体**：隶书/行楷是系统字体；不要打包 `.ttf`。
8. **`frontend/dist`**：源码改了要重新 `pnpm build`；Nginx 不会自动构建。
9. **`data/ui` 是生成的**：改数据只改 `data-3topics.v2.json`，再跑 `tools/build_ui_data.py` + `tools/sync_frontend_data.py`，不要手改 UI JSON。
10. **旧 test.md**：不要读、不要抄数字；验收用 `docs/06`。

---

## 6. 验收命令（最小集）

```bash
# 后端
BASE=http://127.0.0.1:5000
curl -s $BASE/api/health
curl -s $BASE/api/stats
curl -s "$BASE/api/ui/search?q=兰亭"
curl -s "$BASE/api/ui/entries/n0002"
curl -s "$BASE/api/ui/map/points"
curl -s "$BASE/api/ui/graph/n0002?mode=ego"
curl -s "$BASE/api/graph?topic=兰亭"

# 采集包导入（先由 01-采集程序 导出 zip）
curl -s -X POST $BASE/api/import/package \
  -H "Content-Type: application/zip" \
  -H "X-Import-Token: $IMPORT_TOKEN" \
  --data-binary @package.zip

# 前端
cd frontend && pnpm build
```

判定：`code=0`；`/api/stats` records=141；`q=兰亭` total=28；导入后 records 增加且新记录 `待核对`；`pnpm build` 无 TS 错误。

---

## 7. 给 Codex 的启动提示词（复制这一段）

```text
你在 课题V3/02-统一产物-V2 下工作。先读：
1) AGENTS.md
2) docs/01-数据契约-v2.md
3) docs/02-接口契约-v2.md
4) docs/04-后端与导入.md
5) 03-交接文档/任务清单.md（在 ..\03-交接文档\）

现在只做 P0-1：正式 Flask + SQLite 后端骨架（schema.sql/database.py/config.py/models.py/app.py）。
不要做 P1；不要改 frontend 视觉；不要重写 01-采集程序；不要读旧 test.md。
字段/枚举/路径照 docs/01、docs/02；数据用 data/data-3topics.v2.json（141 条，4 位 ID）。
每完成一个文件，列出：改了哪些文件、跑了什么命令、结果、你无法确定的三处。
```

> 之后按 `任务清单.md` 的 P0-2、P0-3……逐步喂，不要一次让它生成全部。

---

## 8. 完成后请回复我

1. 改了哪些文件（路径）。
2. 跑了哪些命令，输出/截图存哪。
3. `/api/stats` 的 records/verified 真实数字。
4. 三个你无法确定、需要我核对的地方。
5. 有没有发现契约冲突（有就停，不要自己二选一）。

---

## 9. 最后

- 这是课程作业，**能演示 > 功能多**；P0 全绿比 P1 半成品重要。
- 数据真实性 > 图好看；0 条已核对是现在最大的短板，先让**人**去核演示路径。
- 采集台已经能用；不要为了“统一”把它推倒重来。
