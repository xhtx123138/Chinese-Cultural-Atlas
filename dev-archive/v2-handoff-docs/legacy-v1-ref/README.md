# 旧 V1 参考（仅 legacy 细节）

> **不要按这两份实现 v2 的前端/数据/新接口。**
> 它们只用于查 legacy 16 个接口的请求/响应，以及旧 6 张表的 DDL/算法细节。
> 冲突时以 `02-统一产物-V2/docs/01-数据契约-v2.md`、`02-接口契约-v2.md` 为准。

| 文件 | 用途 |
|---|---|
| `INTERFACE_CONTRACT-v1.md` | 原 16 个接口的详细 JSON；v2 的 legacy 层沿用 |
| `backend-v1.md` | 6 张表 DDL、networkx 图算法、抓取管线、14 条 curl |

## 与 v2 的两处差异（必须按 v2）

1. `/api/edges` 增加可选 `origin`（manual/import/auto_fetch/algorithm/llm）。
2. 边标 `已核对` 时，同事务把该边 evidence 的 `verified` 置 1。
