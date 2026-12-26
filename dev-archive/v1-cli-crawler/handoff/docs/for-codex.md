# 给 Codex 的任务说明（照抄这段）

> **v1 历史存档（2026-10-19）**：本文件是旧数据包的交接说明；其中“不要抓取/不要 LLM”的要求已作废。
> 新开发以 `课题8-v2/AGENTS.md` 为准；数据已并入 141 条，采集台在 `课题8-v2/crawler/`。

> 你正在接手一个课程项目：**Topic 8「文化主题关联地图」**。
> 已有：数据工具（Python）、三份数据文件、若干旁路 JSON。
> 你要做：把数据导入后端、生成网站。**不要重新生成数据，不要改数据文件里的字段名。**

## 0. 先读什么（按这个顺序）

1. `project/AGENTS.md`（他们的项目总纲，技术栈与红线）
2. `project/docs/INTERFACE_CONTRACT.md`（16 个接口）
3. `project/docs/backend.md`（6 张表、算法）
4. 本目录 `docs/data-dictionary.md`（字段含义）
5. 本目录 `docs/契约变更.md`（**必读：id 位数和数据来源变了**）

## 1. 你的输入

```
handoff/data/data-3topics.json      3 个主题，70 节点 / 68 边（可直接导入）
handoff/data/data-tiers-6topics.json  6 个主题，32 / 27（样例，演示用）
handoff/data/data-huanghelou.json        单主题，5 / 4（证明主题不受名录限制）
tools/                              数据工具（只读参考，不要集成进后端）
samples/                            verify.json / review-queue.json / media.json 的样例
```

## 2. 你要生成什么

| 产出 | 依据 |
|---|---|
| `backend/`（Flask + SQLite，6 张表） | `docs/backend.md` 第 3 章 |
| `import_data.py` | 校验规则见 `docs/data-dictionary.md` 第 3 节 |
| `frontend/`（原生 JS + ECharts） | `docs/frontend.md` |
| 复核页（可选，见第 4 节） | `samples/review-queue.json` |

## 3. 硬约束（违反即返工）

1. **字段名不许改**：`id/topic/name/type/dynasty/source_url/source_title/status/confidence/note`；
   边：`id/topic/source/target/relation/evidence/source_url/status/confidence/evidence_list`。
2. **枚举不许扩**：`type` 六类、`relation` 六种、`status` 三态、`quote_type` 四类。
3. **id 允许 4 位或 5 位**（`^[ne]\d{4,5}$`）。当前数据是 4 位；扩到 400 主题时用 5 位。
4. **`status='已核对'` 必须有 `evidence_list` 或 `evidence`**，否则拒绝导入。
5. **不要调用 LLM 生成数据**。数据里没有 LLM 产出，也不要补。
6. **不要抓取**。数据已经抓好，后端只读库。

## 4. 三个旁路 JSON（不在 data.json 契约内，但前端要用）

| 文件 | 给谁用 | 怎么接 |
|---|---|---|
| `verify.json` | 连线面板 | 按 `edge_id` join，显示「已回查 / 引文对不上」 |
| `review-queue.json` | 复核页 | 一条一条过，见下 |
| `media.json` | 节点面板 | 按 `node_id` join，`access` 六档决定显示方式 |

### 复核页（如果要做）

- 读 `review-queue.json`，`items[]` 每条自带句子、两端、关系、`reason`
- 三个按钮：能 / 不能 / 改关系
- 导出 `review.json`（格式见 `docs/data-dictionary.md` 第 5 节）
- **不要写库**，只导出文件

## 5. 关于「契约变更」那几页

`docs/contract-changes.md` 里列的 5 条，是**我们的建议，不是必须遵守**。

请你对照 `project/docs` 里的原文档自己判断：

- 原文档更合理 → **按原文档**，并写一句为什么不采纳；
- 采纳我们的改法 → 同时更新 `data.md` / `check_data.py` / `backend.md`，别只改代码；
- 都觉得不对 → 提第三种方案，说明理由。

**不能动的只有两样**：字段名、枚举值（数据已经按这个产出了）。

## 6. 验收（跑一遍给我看）

```bash
python import_data.py --file handoff/data/data-3topics.json --dry-run   # 0 错误
python import_data.py --file handoff/data/data-3topics.json
curl -s "127.0.0.1:5000/api/graph?topic=兰亭" | head -c 300              # code:0
```

- 输入「兰亭」→ 出图，节点 ≥ 26、边 ≥ 27
- 点任意连线 → 面板出引文（没有引文的显示「暂无依据」，**不许编**）
- 输入「长安」→ 空态，不报错

## 7. 不要做的事

- 不要改 `data-*.json` 的内容（要改先问数据组）
- 不要把 `tools/` 里的脚本塞进 `backend/`（那是离线工具，依赖会更乱）
- 不要为了图好看删掉 `no_source` 的节点（它们标了低置信度，是故意的）
- 不要给 `status` 加新值（未审核 = `待核对`，界面文案自己换）
