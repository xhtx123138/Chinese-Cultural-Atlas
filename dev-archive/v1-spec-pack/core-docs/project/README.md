# 文化主题关联地图　Culture Topic Graph

> **v1 历史存档（2026-10-19）**：前端已改为「文脉山河」；本项目新入口是 `课题8-v2/README.md`。

> 《移动信息化》课程项目 · 课题 8 · 目标等级：挑战层
> 输入一个主题词（如「兰亭」），看到相关的**文献、书法作品、临本、人物、地点、事件**及其关系；点连线能查到依据，并且**允许你不同意它**。

---

## 30 秒看懂这是什么

大多数"知识图谱"演示的问题是一样的：连线画得很漂亮，但你问它"这条线凭什么"，它答不上来。

这个项目把"依据"当成一等公民：

1. **每条线都必须有人能读懂的依据**（原文 / 著录 / 图版 / 推断四类分开标），没有依据的线只能是灰色的"暂无依据"，不许编。
2. **每条依据都能追到出处**（书名、卷次、链接），别人拿去看得见原文。
3. **人可以说它错**——纠错提交后要审核，采纳时记录被强制降回"待核对"，改过就得重核。
4. **算出来的东西要能解释**——节点大小=关联度，社区=聚类，桥边=一删就断的脆弱依据，全部来自可复现的图算法。

---

## 本地跑起来（3 条命令）

```bash
cd backend
pip install -r requirements.txt
python3 -m database --init            # 建库（6 张表）
python3 import_data.py --file data.json --dry-run   # 先校验
python3 import_data.py --file data.json             # 再入库
python3 app.py                        # 监听 127.0.0.1:5000
```

另开一个终端：

```bash
cd frontend
python3 -m http.server 8080           # 或者直接双击 index.html
```

浏览器打开 `http://127.0.0.1:8080`，输入「兰亭」。

> 前端连的是相对路径 `/api/...`。本地用 `http.server` 起静态页时，需要把 `API_BASE` 指到 `http://127.0.0.1:5000`（见 `docs/frontend.md`「联调」一节）。

---

## 目录

```
backend/    Flask + SQLite：16 个接口、图算法、抓取管线
frontend/   原生 HTML/CSS/JS + ECharts（无构建工具）
deploy/     Nginx 配置与部署脚本
docs/       六份开发文档（见下）
AGENTS.md   给 Codex 的项目总纲
```

## 文档

| 文档 | 内容 |
|---|---|
| [AGENTS.md](AGENTS.md) | 总纲：技术栈、生成顺序、安全红线、验收标准 |
| [docs/INTERFACE_CONTRACT.md](docs/INTERFACE_CONTRACT.md) | 16 个接口的请求/响应协议（前端后端唯一共同语言） |
| [docs/backend.md](docs/backend.md) | 6 张表、算法、抓取管线、14 条验收命令 |
| [docs/data.md](docs/data.md) | 数据来源、`data.json` 格式、核对流程、配额 |
| [docs/frontend.md](docs/frontend.md) | 页面结构、ECharts 配置、配色、移动端 |
| [docs/deploy.md](docs/deploy.md) | 腾讯轻量 + Nginx，可照抄的部署步骤 |
| [docs/test.md](docs/test.md) | 用例、Bug 表、Prompt Log、现场演示脚本 |

---

## 数据从哪来

维基文库、ctext（中国哲学书电子化计划）、中华珍宝馆、故宫博物院数字文物库，逐条标 `source_url` 与核对状态。
**所有素材仅用于课堂演示**，遵守各平台条款；商用受限素材不再分发。

实时规模看 `GET /api/stats`（`records = nodes + edges`，`verified_ratio` 按同一口径算）。

---

## 我们诚实的地方（答辩会被问到）

- 图里明确区分**原文 / 著录 / 图版 / 推断**——"推断"在界面上是黄色的，不假装它是史料。
- 区分**已核对 / 待核对 / 存疑**，并且"已核对"必须有至少一条证据才能标，标不上就标不上。
- 自动抓取的东西**不直接进图**，进"待校核池"，人工点过采纳才入库；页面并排显示清洗前后原文。
- 大模型只出**建议**，每条带"未经核实"警告，采纳要人工点一次，`origin=llm` 留痕。
- 抓不到的、查不实的，宁可留空标「暂无依据」，不编一句话填上。

## 已知限制

- 目前只覆盖 1–2 个主题，样本量不足以代表中国书法史全貌。
- 关联关系是"文献所见关系"的整理，不等于艺术史定论；存在学界争议的条目标「存疑」。
- 中文检索用字二元组 BM25，对同义异形（如「兰亭序 / 兰亭集序」）需靠 `aliases` 补，不能自动语义理解。
- 单机 SQLite + 单进程，仅供课堂演示，不做并发压测。

---

## 分工

| 角色 | 负责 | 产出 |
|---|---|---|
| Codex 操作员 | 接口约定、AGENTS.md、统一收齐并让 Codex 一次生成 | `INTERFACE_CONTRACT.md`、`AGENTS.md` |
| 后端 | 表结构、16 个接口、算法、抓取 | `backend/`、`docs/backend.md` |
| 数据 | 找数据、清洗、标来源与状态 | `data.json`、`docs/data.md` |
| 前端 | 页面、关系图、交互、深浅色、移动端 | `frontend/`、`docs/frontend.md` |
| 部署 | 服务器、Nginx、上线与排查 | `deploy/`、`docs/deploy.md` |
| 测试 | 用例、Bug、Prompt Log、演示脚本 | `docs/test.md` |
