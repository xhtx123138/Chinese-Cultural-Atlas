# 任务清单 · V3 交付

> **2026-10-19 更新**：P0-1～P0-7 已完成（网页后端/导入/API 取数/Nginx）。现在只剩 P1/P2 可选；不要再重写导入链路。
> 详见 `02-统一产物-V2/网页交付说明.md`。

> 用途：给 Codex / 组长排期用。按 P0 → P1 → P2 做；P0 不全绿，不要开始 P1。
> 目录：`02-统一产物-V2/` 是主工程；`01-采集程序/` 已编译好，**不要重写采集台**。
> 数据事实：141 条（72 节点 + 69 边），0 条已核对，17 条边有引文。

---

## 0. 图例

- **P0**：不完成就无法演示/无法导入。
- **P1**：挑战层加分、完整闭环。
- **P2**：体验/合规/后续扩展。
- **人**：必须人做，Codex 不能替代（核对史料、签字、拍板）。

---

## 1. P0（先做，按顺序）

| ID | 任务 | 输入 | 产出 | 验收 | 依赖 |
|---|---|---|---|---|---|
| **P0-1** | 正式后端骨架：Flask + SQLite，6 张表 + `media` 表 | `docs/04-后端与导入.md` 第 2 节；旧 `backend.md` DDL | `backend/schema.sql`、`database.py`、`config.py`、`models.py`、`app.py` | `python -m database --init` 成功；6 表 + `media`；`/api/health` `code:0` | — |
| **P0-2** | 数据导入：141 条 legacy → SQLite | `data/data-3topics.v2.json` | `backend/import_data.py`、`backend/data.json` | `--dry-run` 0 错误；正式导入后 `/api/stats` records=141；无悬空边/自环 | P0-1 |
| **P0-3** | UI 7 接口 | `docs/02-接口契约-v2.md` 第 3 节；`data/ui/*.json` | `/api/ui/facets|search|entries/<id>|map/points|graph/<id>|places/<id>/entries|topics` | `q=兰亭` total=28；`entries/n0002` 有 relations/places/sources；map 10 点 | P0-2 |
| **P0-4** | legacy P0 1–9 | 旧 `INTERFACE_CONTRACT.md`；`docs/02` 第 2 节 | topics/graph/evidence/corrections(POST/GET)/nodes/edges/import/auto_fetch | 9 条 curl 全 `code:0`；标“已核对”无证据被拒；`/api/edges` 收 `origin` | P0-1/2 |
| **P0-5** | 采集包导入 | `docs/01` 第 6 节、`docs/02` 第 4 节；采集台导出 zip | `POST /api/import/package` | 采集台 zip 导入 `code:0`；新记录默认待核对；ID 重映射；无自环；media 复制 | P0-1/2 |
| **P0-6** | 前端接 API（或明确保留静态） | `frontend/src/data.ts`、`/api/ui/*` | 数据层从静态 JSON 切到 API；失败回退静态 | 首页/搜索/词条/图谱/小地图与静态版一致；导入后新词条可见 | P0-3/5 |
| **P0-7** | 部署打通 | `docs/06-部署与验收.md` | `deploy/nginx.conf`、`deploy.sh` 或操作记录 | `pnpm build`；Nginx root=`frontend/dist`；`/api/` 反代 5000；刷新 `/entry/n0002` 不 404 | P0-3/6 |

> P0-6 如果时间不够，可以**暂时保留静态数据**，但要在答辩时说明“导入后需重新 build”；这样 P0-5 的导入仍能演示。

---

## 2. P1（挑战层加分）

| ID | 任务 | 输入 | 产出 | 验收 | 依赖 |
|---|---|---|---|---|---|
| **P1-1** | 图算法完整实现 | 旧 `backend.md` 第 6 章；`docs/02` `/api/analyze` | centrality/community/bridges/path/isolated | 兰亭图有中心度/社区/桥边；`bridges` 返回边 id；`path` 跳数=hops 长度；`isolated` 有昭陵 | P0-2 |
| **P1-2** | 候选建议 + LLM | `docs/02` `/api/candidates`；旧 `llm_assist.py` | 缺证据/建议边/LLM 三块 | `use_llm=1` 无 key 仍 `code:0`；LLM 建议带 warning；采纳走 `/api/edges` 且 `origin=llm` | P0-2/4 |
| **P1-3** | 抓取 + 候选池 | `docs/02` `/api/auto_fetch`、`fetch_candidates` | 维基文库抓取→清洗→候选池→采纳/丢弃 | 抓取不直接入库；raw/cleaned 预览；accept 建边+证据；reject 必填 note | P0-2 |
| **P1-4** | 纠错审核闭环 | `docs/02` `/api/corrections/<id>/review` | adopt/reject；adopt 降级待核对 | 采纳后目标字段变、状态降待核对；已处理再审 `PARAM_INVALID` | P0-4 |
| **P1-5** | 数据核对（人） | 141 条数据；演示路径清单 | 10–15 条已核对 + 每条边至少 1 条 evidence；关键边 2 条证据 | `verified>0`；演示边 `tag=依据充分`；评审能 3 分钟找到原文 | 人 + P0-3 |
| **P1-6** | 真实测试记录 | `docs/06` 验收清单 | 截图/curl 输出/测试记录 | 不再出现 192/67%；数字与 `/api/stats` 一致 | P0 全绿 |

> P1-5 是**人**的任务，Codex 只负责做“复核页/接口/统计”；不要让它编数据。

---

## 3. P2（体验/合规/扩展）

| ID | 任务 | 说明 |
|---|---|---|
| P2-1 | 标准地图替换 | 当前 `china.geo.json` 是 DataV 演示底图；上线前换自然资源部标准地图，标注审图号 |
| P2-2 | 字体/品牌 | 隶书/行楷是系统字体；无字体机器会降级。可做 SVG 字标，不打包 `.ttf` |
| P2-3 | 图片版权 | 采集台 `license` 默认“待确认”；导出前补授权/署名；未确认不公开 |
| P2-4 | 深色模式 | UI 提示词列为 P2；当前未做，保持宣纸质感即可 |
| P2-5 | 400 主题/5 位 ID | 当前 4 位；扩到 400 主题再切 5 位，需同步所有正则/文档 |
| P2-6 | 性能/缓存 | 数据 <200 条，无需缓存；Nginx 静态缓存即可 |

---

## 4. 人做的部分（Codex 不能替代）

| ID | 谁 | 任务 | 截止 |
|---|---|---|---|
| H-1 | 数据组 + 测试 | 核演示路径 10–15 条，逐条 `source_url + locator + quote` 能在 3 分钟内找到 | 答辩前 |
| H-2 | 组长 | 向老师确认“已核对 >60%”是不是硬要求；是则排 85 条 | 本周 |
| H-3 | 测试 | 按 `docs/06` 真跑一轮，保存 curl/截图；不再用旧 test.md 数字 | P0 后 |
| H-4 | 部署 | 服务器、域名/IP、`IMPORT_TOKEN`、两台设备预演 | 答辩前 3 天 |
| H-5 | 全组 | 确认“事件”作为第 5 类是否接受；不接受则只进时间轴 | 本周 |

---

## 5. 建议排期（7 天）

| 天 | 做什么 | 当天验收 |
|---|---|---|
| D1 | P0-1 建库 + P0-2 导入 | 141 条 0 错误；`/api/stats` 141 |
| D2 | P0-3 UI 7 接口 | `q=兰亭` 28；`entries/n0002` 完整 |
| D3 | P0-4 legacy P0 1–9 | 9 条 curl 全绿 |
| D4 | P0-5 package 导入 | 采集台 zip 导入成功；默认待核对 |
| D5 | P0-6 前端接 API / P0-7 部署 | 首页/词条/导入后可见；刷新不 404 |
| D6 | P1-1/P1-2/P1-3/P1-4 | 图算法/候选/抓取/纠错闭环 |
| D7 | H-1/H-3 + 彩排 + 截图 | 演示路径有“依据充分”；数字与 PPT 一致 |

> 只有 3 天：只做 P0-1～P0-5 + 本地演示；砍 P1-2/P1-3，不要砍 P0-4/P0-5。

---

## 6. 一句话

**先把 141 条导进去、把 UI 7 接口和 package 导入跑通；再谈图算法和抓取。0 条已核对是答辩最大风险，人要先动。**
