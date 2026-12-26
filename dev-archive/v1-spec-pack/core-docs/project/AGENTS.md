# AGENTS.md —— 给 Codex 的项目总纲

> **v1 历史存档（2026-10-19）**：本文件已被 `课题8-v2/` 取代，仅作历史参考。
> 新开发请从 `课题8-v2/AGENTS.md` 开始；数据/接口以 `课题8-v2/docs/01-数据契约-v2.md`、`02-接口契约-v2.md` 为准。

> 课题 8「文化主题关联地图」　·　课程：《移动信息化》　·　目标等级：**挑战层（优秀线）**
> 本文件是**唯一的总入口**。Codex 生成代码前必须按顺序读完本文件与 `docs/` 下的六份文档。
> 维护人：Codex 操作员　·　版本 v1.0（2026-10-17）

---

## 0. 先读这一节（30 秒）

你要生成的是一个**能当场演示**的课程作业，不是产品原型。因此：

1. **宁可功能少一点，也要全部跑通。** 任何一处 500 错误都会在答辩现场放大。
2. **不许自己发明字段名、接口路径、枚举值。** 抄文档，抄错比写错更难查。
3. **不许为了"更专业"改技术栈。** 前端纯 HTML/CSS/JS + ECharts，后端 Flask + SQLite，就这四样。
4. **数据真实性高于一切。** 不许为了让图好看而编造史料。

---

## 1. 项目一句话

用户输入一个主题词（如"兰亭"），网页用 ECharts 力导向图展示相关的**文献、书法作品、临本、人物、地点、事件**及其六种关系；点节点看详情，点连线看**依据**；支持人工纠错、手动添加、自动抓取（抓来的数据必须人工校核才入库）。

---

## 2. 文档清单与权威顺序

| 文件 | 管什么 | 权威度 |
|---|---|---|
| `docs/backend.md` | 表结构、字段名、算法、抓取管线、验收命令 | **数据与字段的最高权威** |
| `docs/INTERFACE_CONTRACT.md` | 16 个接口的请求/响应协议 | **接口协议的最高权威** |
| `docs/data.md` | 数据来源、`data.json` 结构、核对流程、配额 | 数据内容 |
| `docs/frontend.md` | 页面结构、ECharts 配置、样式 token、移动端 | 视觉与交互 |
| `docs/deploy.md` | 服务器、Nginx、启动、排查 | 部署步骤 |
| `docs/test.md` | 用例、Bug 表、Prompt Log、演示脚本 | 验收依据 |

**冲突处理（重要）**：`backend.md` 与 `INTERFACE_CONTRACT.md` 若对同一字段给出不同写法，**立即停止生成并报告冲突**，不许自行二选一。其余四份文档与这两份冲突时，以这两份为准。

---

## 3. 目录结构（不得增删一级目录）

```
project/
├── backend/
│   ├── app.py              # 路由、统一响应、错误处理、访问日志
│   ├── database.py         # 连接、建表、事务
│   ├── schema.sql          # 6 张表 DDL（逐字照 backend.md 第 3 章）
│   ├── models.py           # 校验 + CRUD
│   ├── config.py           # 枚举白名单、阈值、开关
│   ├── similarity.py       # BM25 中文检索
│   ├── graph_analysis.py   # 图算法（networkx）
│   ├── llm_assist.py       # DeepSeek 建议（只建议，不入库）
│   ├── auto_fetch.py       # 维基文库抓取 → 清洗 → 候选池
│   ├── import_data.py      # data.json 校验 + 事务导入
│   ├── data.json           # 种子数据
│   ├── requirements.txt
│   └── logs/               # 运行时生成
├── frontend/
│   ├── index.html
│   ├── style.css
│   ├── graph.js            # ECharts 渲染、交互、筛选
│   ├── panel.js            # 右侧面板、表单、纠错、校核
│   └── vendor/echarts.min.js   # 本地放一份，防现场断网
├── deploy/
│   ├── nginx.conf
│   └── deploy.sh
├── docs/                   # 六份文档 + 本文件的说明性副本不重复放
└── AGENTS.md               # 本文件
```

---

## 4. 技术栈与依赖（不许加、不许减）

**后端**（Python 3.10+）
```
Flask==3.0.3
flask-cors==4.0.1
requests==2.32.3
networkx==3.3
```
**禁止**：`torch`、`sentence-transformers`、`jieba`、`pandas`、`numpy`、`mysql`、`redis`、`docker`、`celery`、任何 ORM。
理由：服务器 2 核 2G，装不下；中文检索用字二元组即可，不需要分词库。

**前端**
- 原生 HTML/CSS/JS（ES6），**不许** Vue / React / 任何构建工具 / npm。
- ECharts 5.x：优先 `frontend/vendor/echarts.min.js`（本地），CDN 只作 fallback。
- 不许引入 jQuery、Bootstrap、Tailwind。

---

## 5. 生成顺序（一次生成 ≠ 一个 prompt 出全部）

严格按此顺序，**每步跑通再进下一步**：

| 步 | 产出 | 验收 |
|---|---|---|
| 1 | `schema.sql` + `database.py` + `config.py` | `python3 -m database --init` 建库成功，6 张表存在 |
| 2 | `models.py` + `app.py` 的 P0 接口（1–9） | `curl /api/health`、`/api/topics`、`/api/graph` 都返回 `code:0` |
| 3 | `import_data.py` + `data.json` | `--dry-run` 无错误，正式导入后 `/api/stats` 有数 |
| 4 | `graph_analysis.py` + `similarity.py` | `/api/analyze`、`/api/candidates` 有输出 |
| 5 | `frontend/` 四件 | 浏览器出图、点线出依据、能加能改 |
| 6 | `auto_fetch.py` + `llm_assist.py` | 抓取进候选池、校核能入库；断网时不崩 |
| 7 | `deploy/` | 按 `docs/deploy.md` 在服务器跑通 |

第 6 步可以砍（砍了不掉维度，只是少了加分）；第 1–5 步**一步都不能少**。

---

## 6. 数据契约（抄错就会全盘返工）

```
node.type      : 文献 | 书法作品 | 临本 | 人物 | 地点 | 事件
edge.relation  : 创作 | 临摹 | 记载 | 交游 | 收藏 | 题跋
status         : 已核对 | 待核对 | 存疑
quote_type     : 原文 | 著录 | 图版 | 推断
origin         : manual | import | auto_fetch | algorithm | llm
```

- 节点 id `n0001`，边 id `e0001`，由后端生成。
- 节点出处字段是 `source_url` / `source_title`；`edges.source` / `edges.target` 是**节点 id**，两者不是一回事，**不许合并**。
- 统一响应 `{code, message, data}`；`code` 只有 0 / 1；业务错误一律 HTTP 200。
- 证据是一张表（一条边可多条），`edges.evidence` 只是摘要。
- **`status='已核对'` 必须有至少一条 evidence**，否则 `EVIDENCE_REQUIRED`。这条校验写在 `models.py`，任何写入路径都要过它。

---

## 7. 安全与运维红线（被评审查到会扣分，但不是代码错误）

1. `app.run(host="127.0.0.1", port=5000, debug=False)` —— **不许 `0.0.0.0`，不许 `debug=True`**。
2. `DEEPSEEK_API_KEY` 只从环境变量读，**不许写进任何 .py / .js / .md**。
3. 所有 SQL 用 `?` 参数化，**禁止 f-string 拼 SQL**。
4. `data.json` 的 `IMPORT_TOKEN`（`POST /api/import` 需 `X-Import-Token`），默认值 `change-me-before-deploy` 必须在部署文档里要求改。
5. `.gitignore` 必须含：`.env`、`logs/`、`*.db`、`__pycache__/`。
6. 返回给前端的错误信息不许带 traceback、绝对路径、密钥。

---

## 8. 代码规范

**Python**
- 单文件 ≤ 400 行；函数 ≤ 50 行；超过就拆到 `models.py`。
- 所有外部调用包 `try/except`，异常降级不抛 500（抓取、LLM 尤其）。
- 注释写"为什么"，不写"是什么"；中文注释，UTF-8。
- 不许 `print` 调试（用 `logging`），不许 `app.run(debug=True)` 上服务器。

**JS**
- 不污染全局：一个文件一个 IIFE 或 `const App = {...}`。
- 所有 `fetch` 走统一封装 `api(path, options)`，内部处理 `code` 与 `error_type`，**不许每个函数各写一遍**。
- `JSON.parse` 必须 try/catch；接口失败显示错误态，不许白屏。
- `window.addEventListener('resize')` 必须 `myChart.resize()`；切主题前 `dispose()`。

**CSS**
- 颜色一律 `var(--xxx)`，**不许出现 `#1e88e5` 这类裸色值**（`style.css` 的 `:root` 和 `[data-theme=dark]` 两处除外）。
- 圆角统一 `8px`，按钮高 `36px`，字体栈以 `"Microsoft YaHei"` 开头。

---

## 9. 验收标准（生成完必须自己跑一遍）

按 `docs/backend.md` 第 12 章的 14 条 curl 全绿，外加：

- [ ] 浏览器输入"兰亭" → 3 秒内出图，节点按类型分色，连线带关系名
- [ ] 点节点 → 右侧面板出详情（**不发起网络请求**）
- [ ] 点连线 → 面板出证据列表 + `tag` 颜色
- [ ] 纠错表单：理由 <5 字被拒；提交后提示"待审核"
- [ ] 手动添加：加节点拿到 id，再加边成功；标"已核对"但无证据被拒
- [ ] 深色模式切换后刷新仍是深色
- [ ] 手机宽度 375px 下无横向滚动，面板从底部弹出
- [ ] 断开后端 → 页面显示错误态，不是白屏
- [ ] `logs/app.log` 有访问记录与耗时
- [ ] `git status` 里没有 `.env` / `logs/` / `*.db`

---

## 10. 提交物

```
culture-graph.zip
├── backend/ frontend/ deploy/ docs/ AGENTS.md README.md
└── （不含 .env / logs / *.db / __pycache__）
```
`README.md` 至少写：一句话简介、如何本地运行、如何部署（指向 `docs/deploy.md`）、演示账号/口令、截图两张。

---

## 11. 给 Codex 的提示词模板

生成任何一块之前，先用这句话把上下文喂足：

```
读 project/AGENTS.md 与 docs/backend.md、docs/INTERFACE_CONTRACT.md。
按 AGENTS.md 第 5 章第 N 步生成 <文件名>。
硬约束：字段名与枚举照 docs/backend.md 第 3 章 / 第 13 章，接口协议照 docs/INTERFACE_CONTRACT.md，不许改名，不许加依赖。
只输出这个文件，不要顺带改别的文件。生成完列出你无法确定的三处，我去核对。
```

最后一句是关键：**逼它把不确定的地方说出来**，比它自作聪明强。
