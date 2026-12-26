# AGENTS.md — 课题8 v2 总纲（给 Codex）

> **V3 更新**：生产后端、`/admin` 导入页、Nginx/systemd 部署已落地；见 `backend/README.md`、`deploy/README.md`。
> 下文第 5 章的“Flask 待生成”是历史计划，以当前代码为准；不要再重写后端。

> **V3 交付包说明**：本目录是 `课题8-v2/` 的统一产物（不含采集程序）。
> 采集程序在 `..\01-采集程序\`；下文出现的 `crawler/` 路径请替换为 `..\01-采集程序\src\`。
> 交接任务见 `..\03-交接文档\`。

> 课题 8「文化主题关联地图」· 目标：挑战层
> 版本：v2.0（2026-10-19）
> **本文件是唯一总入口。** 生成代码前按顺序读：
> `docs/00-总览与裁决.md` → `docs/01-数据契约-v2.md` → `docs/02-接口契约-v2.md` → 本文件第 5 章要生成的那一块。
> **不要读**旧 `docs/frontend.md`（ECharts）、旧 `docs/test.md`（数字是假的）；旧 16 接口细节可参考旧 `INTERFACE_CONTRACT.md`。

---

## 0. 30 秒

1. 前端是 **文脉山河**：React 18 + TypeScript + Vite + d3-geo；不是 ECharts，不是纯 HTML。
2. 后端保留旧 16 个 `/api/...`，新增 7 个 `/api/ui/...` 和 1 个 `POST /api/import/package`。
3. 数据唯一源：`data/data-3topics.v2.json`（141 条 = 72 节点 + 69 边）；UI 数据由 `tools/build_ui_data.py` 生成，人工 docx 增量由 `tools/merge_human_docx.py` 合并（现 84 词条 / 11 地点 / 75 关系 / 4 主题）。
4. 采集程序是独立本地工具：在 `..\01-采集程序\src\`（零依赖），不要把采集程序塞进 `backend/`。
5. 不许编数据；不许把机器置信度当“已核对”；不许改字段名/枚举/路径。

---

## 1. 项目一句话

用户输入主题/人物/地点/作品，网页用中国地图 + 关系图谱展示相关词条与关系；点词条看时间轴、作品、关系、出处；支持纠错；采集台把新资料清洗、评分、人工复核后打包导入。

---

## 2. 权威顺序

| 文件 | 管什么 | 权威度 |
|---|---|---|
| `docs/01-数据契约-v2.md` | 字段、枚举、ID、状态、采集包 | **数据最高** |
| `docs/02-接口契约-v2.md` | legacy 16 + UI 7 + 导入 | **接口最高** |
| `docs/00-总览与裁决.md` | 已拍板的 6 件事 | 方向 |
| `docs/03-采集程序.md` | 采集台行为 | 采集 |
| `docs/04-后端与导入.md` | 表结构、UI 组装、package 导入 | 后端 |
| `docs/05-前端-文脉山河.md` | 页面、路由、组件、视觉 | 前端 |
| `docs/06-部署与验收.md` | 构建、Nginx、验收 | 部署 |
| 根目录 `文脉山河-前端UI提示词.md` | 视觉设计依据 | **只读，不改方向** |

冲突时：**数据/接口 > 其他**；旧 v1 文档与 v2 冲突时，以 v2 为准。

---

## 3. 目录结构（不得增删一级目录）

```
02-统一产物-V2/
├── AGENTS.md
├── README.md
├── docs/                 # 7 份 v2 文档 + 07 人工数据 + 08 地名 + 09 GitHub
├── data/
│   ├── data-3topics.v2.json
│   └── ui/{entries,places,relations,topics,facets}.json
├── tools/build_ui_data.py
├── frontend/             # React + TS + Vite
├── backend/              # 生产后端（stdlib HTTP + JSON）
└── deploy/               # Nginx + systemd / 腾讯云 2C2G

..\01-采集程序\src\       # 采集台（独立，不要合并）
```

---

## 4. 技术栈（v2）

**前端**
- React 18 + TypeScript + Vite；`d3-geo` 画地图；关系图自写 SVG/径向布局。
- 不引入 Ant Design/Element Plus/Tailwind；样式用 CSS 变量 + 单文件 `app.css`。
- 数据默认静态 `src/data/*.json`；可选 `VITE_API_BASE` 接后端。

**后端**
- Python 3.10+ 标准库 `http.server`；数据用 `data/ui/*.json`；单进程 + 线程。
- 不引入 Flask/gunicorn/SQLite；部署靠 Nginx + systemd。
- 绑 `127.0.0.1:5000`；Nginx 反代 `/api/` 和 `/media/`。

**采集台**
- Python 标准库；`http.server` + `sqlite3` + `urllib`；不许加第三方依赖。
- 只监听 `127.0.0.1:5100`。

---

## 5. 当前状态（不要重写）

| 模块 | 状态 |
|---|---|
| `backend/server.py` | ✅ 生产后端：UI 7 + bootstrap + package 导入 + 常用 legacy；零依赖 |
| `frontend/` | ✅ 已接 `/api/ui/bootstrap`，导入后刷新即扩充；`/admin` 导入、`/curate` 校对、`/exhibition` 3D、`/games` 小游戏 |
| `data/ui/*.json` | ✅ 初始 72/10/69；人工 docx 增量后 84 词条/11 地点/75 关系/4 主题；导入会追加 |
| `deploy/` | ✅ Nginx + systemd + 2C2G 步骤 |
| 图表算法/纠错审核 | 🟡 简化/未实现；按需再做，不要动导入链路 |

**验收以 `docs/06-部署与验收.md` + `backend/README.md` + `deploy/README.md` 为准。**

---

## 6. 数据契约（抄错就返工）

```
node.type      : 文献 | 书法作品 | 临本 | 人物 | 地点 | 事件
edge.relation  : 创作 | 临摹 | 记载 | 交游 | 收藏 | 题跋
status         : 已核对 | 待核对 | 存疑
quote_type     : 原文 | 著录 | 图版 | 推断
origin         : manual | import | auto_fetch | algorithm | llm
UI type        : 人物 | 地点 | 作品 | 事件（+ genre 体裁筛选）
```

- ID：`n0001` / `e0001`（4 位）；采集包可用 `n9xxx/e9xxx`，导入时重映射。
- 节点出处：`source_url` / `source_title`；边的 `source/target` 是节点 id，不许合并。
- 信封：`{code,message,data}`；`code` 0/1；业务错误 HTTP 200。
- `status=已核对`：边至少 1 条 evidence；节点至少深链接 + `source_title` + 3 分钟测试。
- 机器置信度 ≠ 已核对；只有人工 review 才写已核对。
- 边标已核对时，evidence `verified=1`。
- `/api/edges` 接受可选 `origin`；`/api/auto_fetch` 默认 `limit=5`；`/api/candidates` 的 `use_llm` 默认 0。

---

## 7. 安全红线

1. `server.py` 只绑 `127.0.0.1:5000`；不许 `0.0.0.0`；Nginx 反代。
2. `DEEPSEEK_API_KEY` / `IMPORT_TOKEN` 只从环境变量读；不许写进 `.py/.js/.md/.json`。
3. 所有 SQL 用 `?` 参数化；禁止 f-string 拼 SQL。
4. `POST /api/import` 与 `/api/import/package` 校验 `X-Import-Token`。
5. `.gitignore` 含 `.env`、`logs/`、`*.db`、`__pycache__/`、`crawler/media/`、`crawler/exports/`。
6. 错误响应不带 traceback/绝对路径/密钥。
7. 采集台不抓登录页、不绕付费/水印；默认低频；`license=待确认` 不得对外发布。

---

## 8. 代码规范

**Python**：单文件 ≤400 行、函数 ≤50 行；外部调用 try/except；`logging` 不用 `print`；中文注释写“为什么”。

**TS/React**：
- 组件一个文件一个默认导出；类型放 `types.ts`；
- 不直接 `dangerouslySetInnerHTML` 未转义内容；本项目的 `highlight` 已转义；
- 所有颜色/字号走 CSS 变量或 `format.ts` 常量，不在组件里散落十六进制；
- 静态数据与 API 二选一，不要两套同时渲染。

**CSS**：颜色走变量；圆角 2px；阴影极轻；禁止紫色渐变/玻璃拟态/大圆角。

---

## 9. 验收（生成完自己跑）

- [ ] `pnpm build` 无 TS 错误；`dist/index.html` 存在。
- [ ] 首页 1440×900 无横向滚动；地图 11 点；搜索“兰亭”28 条。
- [ ] 词条页有标题/时间轴/作品/关联/关系图/小地图/出处。
- [ ] `/api/ui/search?q=兰亭` 28 条；`/api/ui/entries/n0002` 完整。
- [ ] `/api/stats` records=141；verified=0；不伪造 67%。
- [ ] 采集台导出的 zip 能 `POST /api/import/package`；新记录待核对。
- [ ] 刷新 `/entry/n0002` 不 404（Nginx `try_files`）。
- [ ] `git status` 没有 `.env/logs/*.db/media/exports`。

---

## 10. 给 Codex 的提示词模板

```text
读 02-统一产物-V2/AGENTS.md、docs/01-数据契约-v2.md、docs/02-接口契约-v2.md。
按 AGENTS.md 第 5 章第 N 步生成 <文件/模块>。

硬约束：
1. 前端 React 18 + TS + Vite + d3-geo；不要 ECharts/纯 HTML。
2. 后端 Python 标准库 + JSON；16 个 legacy 接口保留；新增 7 个 `/api/ui/*`、`/api/ui/bootstrap` 和 `/api/import/package`。
3. 数据用 data/data-3topics.v2.json（141 条，4 位 ID）；不要用旧 5 位数据。
4. 字段/枚举/路径照 docs/01、docs/02；不许改名、不许加依赖。
5. 不要读旧 docs/frontend.md 与旧 docs/test.md；不要改 文脉山河 提示词的视觉方向。
6. 只输出这个模块，不要顺带改别的；生成完列出你无法确定的三处。

验收：按 docs/06-部署与验收.md 第 5 节逐条打勾。
```

> 最后一句是关键：**逼它把不确定的地方说出来**，比它自作聪明强。
