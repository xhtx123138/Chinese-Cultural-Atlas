# 后端与导入 v2

> **V3 已落地**：当前生产后端是 `backend/server.py`（Python 标准库 + JSON），不是本文最初计划的 Flask + SQLite；接口形状一致，部署见 `deploy/README.md`。
> 下文表结构/算法是历史设计参考；以 `backend/README.md` 的已实现清单为准。
> 版本：v2.0（2026-10-19）
> 旧 `docs/backend.md` 的 6 张表、算法、抓取管线、安全红线继续有效；本文件只写 **v2 增量**：
> ① UI 层接口；② 采集包导入；③ 字段/状态变化；④ legacy 兼容。
> 代码目录：`backend/`（当前前端先用静态数据，后端按本文件生成）。

---

## 1. 技术栈（不变）

- Python 3.10+；Flask 3 + SQLite；单进程、单 worker。
- 依赖仍只有四个：`Flask==3.0.3`、`flask-cors==4.0.1`、`requests==2.32.3`、`networkx==3.3`。
- 不引入 ORM、MySQL、Redis、Docker；2C2G 服务器能跑。
- 绑 `127.0.0.1:5000`，由 Nginx 反代 `/api/`；**不许 `0.0.0.0`**。

---

## 2. 表结构（在旧 6 表上增量）

旧 6 表：`topics / nodes / edges / evidence / corrections / fetch_candidates`。v2 增加：

```sql
-- 节点：UI 展示字段
ALTER TABLE nodes ADD COLUMN ui_type   TEXT NOT NULL DEFAULT '';  -- 人物/地点/作品/事件
ALTER TABLE nodes ADD COLUMN subtype   TEXT NOT NULL DEFAULT '';  -- 文献/书法作品/临本/事件
ALTER TABLE nodes ADD COLUMN genre     TEXT NOT NULL DEFAULT '';  -- 序/诗/词/赋/记/帖...
ALTER TABLE nodes ADD COLUMN years     TEXT NOT NULL DEFAULT '';
ALTER TABLE nodes ADD COLUMN aliases   TEXT NOT NULL DEFAULT '';  -- 逗号分隔
ALTER TABLE nodes ADD COLUMN summary   TEXT NOT NULL DEFAULT '';
ALTER TABLE nodes ADD COLUMN lon       REAL;
ALTER TABLE nodes ADD COLUMN lat       REAL;

-- 证据：人工核对标记 + 抓取留痕
ALTER TABLE evidence ADD COLUMN verified    INTEGER NOT NULL DEFAULT 0;
ALTER TABLE evidence ADD COLUMN source_site TEXT NOT NULL DEFAULT '';
ALTER TABLE evidence ADD COLUMN fetched_at  TEXT NOT NULL DEFAULT '';
ALTER TABLE evidence ADD COLUMN quote_hash  TEXT NOT NULL DEFAULT '';

-- 图片（新表）
CREATE TABLE IF NOT EXISTS media (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id     TEXT NOT NULL DEFAULT '',
    edge_id     TEXT NOT NULL DEFAULT '',
    url         TEXT NOT NULL DEFAULT '',
    page_url    TEXT NOT NULL DEFAULT '',
    local_path  TEXT NOT NULL DEFAULT '',
    mime        TEXT NOT NULL DEFAULT '',
    bytes       INTEGER NOT NULL DEFAULT 0,
    license     TEXT NOT NULL DEFAULT '待确认',
    credit      TEXT NOT NULL DEFAULT '',
    hash        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_media_node ON media(node_id);
```

> 如果不想改旧表，也可以把 UI 字段放进 `nodes.extra_json`；但 v2 建议显式列，查询简单。

---

## 3. UI 层实现

### 3.1 从表到 Entry

```python
TYPE_MAP = {"人物":"人物","地点":"地点","文献":"作品","书法作品":"作品","临本":"作品","事件":"事件"}

def to_entry(node, edges, evidence, media):
    rels = []
    for e in edges:
        other = e["target"] if e["source"] == node["id"] else e["source"]
        rels.append({"id": e["id"], "name": other["name"],
                     "type": TYPE_MAP[other["type"]], "label": e["relation"],
                     "direction": "out" if e["source"] == node["id"] else "in"})
    return {
        "id": node["id"], "name": node["name"], "type": TYPE_MAP[node["type"]],
        "subtype": node["type"], "topic": node["topic_name"], "dynasty": node["dynasty"],
        "years": node["years"], "aliases": split(node["aliases"]),
        "summary": node["summary"] or node["note"],
        "tags": [node["type"], node["dynasty"], node["topic_name"]],
        "genre": node["genre"], "timeline": build_timeline(node, edges),
        "works": build_works(node, edges, evidence),
        "places": build_places(node, edges),
        "relations": rels,
        "sources": build_sources(node, evidence),
        "confidence": node["confidence"], "status": node["status"],
        "media": [m for m in media if m["node_id"] == node["id"]],
        "legacy": {"id": node["id"], "type": node["type"], "topic": node["topic_name"]},
    }
```

- `timeline` / `works` / `places` 可由 SQL join 或 Python 组装；当前数据量 <200，Python 组装足够。
- 地点 `lon/lat` 为空时不进 `/api/ui/map/points`。
- `genre` 只对作品；`focus=体裁` 用 `genre` 过滤。

### 3.2 搜索

- SQL 先按 `topic`/`type`/`dynasty` 过滤，再在 Python 里做名称/别名/摘要匹配；数据量小，不必上 FTS。
- `relation=1`：先取种子，再查一跳边；不递归。
- `block`：排除朝代；`focus`：`体裁` 看 `genre`，其余看 `ui_type`。
- 返回 `items/places/total/tookMs/relatedFrom`。

### 3.3 图谱

- `ego`：中心 + 最多 8 个邻居；`full`：同主题最多 20 个节点 + 它们之间的边。
- 节点形状 `{id,name,type}`；边 `{id,source,target,label}`。
- 不要在这里跑 networkx；`/api/analyze` 才跑图算法。

---

## 4. 采集包导入 `POST /api/import/package`

### 4.1 请求

```
Content-Type: application/zip
X-Import-Token: <IMPORT_TOKEN>
Body: zip
```

zip 内：

```
manifest.json
data.json
review.json
media/...
README.txt
```

### 4.2 算法（单事务）

1. **校验**：`manifest.format == "culture-graph-package"`、`version` 兼容、`data.json` 可解析；节点/边/证据字段与枚举；`source != target`；无悬空边；无重复 `(source,target,relation)`。
2. **重映射**：按顺序为每个节点分配下一个空闲 `n####`（从 `SELECT MAX(id)` 起），记录 `old_id -> new_id`；边 `source/target` 替换；边 id 同理分配 `e####`。
3. **写 topics**：不存在则建；`name` 唯一。
4. **写 nodes**：`type` 保留 6 类；`ui_type/subtype/genre/lon/lat` 由包内字段或类型映射补；状态默认 `待核对`；`origin` 不在 nodes。
5. **写 edges + evidence**：状态默认 `待核对`；`evidence_list` 逐条写 `evidence`；`verified` 默认 0；`origin` 默认 `auto_fetch`。
6. **写 media**：复制 `media/` 文件到 `backend/media/`；`media` 表按映射后的 `node_id` 插入；`license/credit` 缺失标“待确认”。
7. **review**：若 `review.json` 中候选 `status=approved` 且 `data_status=已核对`，把对应节点/边的状态置 `已核对` 并写 `reviewer/reviewed_at`；边的 evidence `verified=1`。**没有 review 的包一律待核对。**
8. **提交**：全成功才 commit；任何一条错 → rollback，返回 `errors`。

### 4.3 返回

```json
{"code":0,"message":"导入完成","data":{
  "inserted":{"topics":1,"nodes":2,"edges":1,"evidence":3,"media":1},
  "updated":{"nodes":0,"edges":0},
  "skipped":0,"errors":[],
  "remap":{"n9001":"n0030","n9002":"n0031","e9001":"e0029"}
}}
```

### 4.4 幂等

- 同一包重复导入：节点按 `(topic,name,type)` 已存在则复用/更新空字段；边按 `(source,target,relation)` 跳过；不重复造节点。
- `manifest.data_sha256` 可存 `imports` 表，完全相同的包直接返回“已导入”。

---

## 5. legacy 16 接口兼容

| 接口 | v2 实现要点 |
|---|---|
| `/api/topics` | 从 `topics` + 统计视图；`verified_ratio = verified/(nodes+edges)` |
| `/api/graph?topic=` | 从 nodes/edges 组装；节点 `type` 用 **6 类**（不是 UI 的 5 类）；`analyze=0` 时省略 weight/community |
| `/api/evidence/<id>` | 边 + evidence + chain + tag；`verified` 已在标“已核对”时置 1 |
| `/api/nodes` / `/api/edges` | 写 nodes/edges；`ui_type` 自动映射；`/api/edges` 接受可选 `origin` |
| `/api/import` | 旧 JSON 导入；与 package 导入共用校验/重映射，只是不带 media |
| `/api/auto_fetch` | 保留；`limit` 默认 5；失败 `FETCH_FAILED`；抓取进 `fetch_candidates`，不直接入库 |
| `/api/analyze` | networkx：degree/betweenness、louvain(seed=42)、bridges(转边 id)、shortest_path、isolated |
| `/api/candidates` | 缺证据 + 建议边 + LLM 建议；`use_llm` 默认 0；只读 |
| `/api/stats` | 数量、来源、状态、origin、fetch 计数；`records=nodes+edges` |
| `/api/fetch_candidates` | 待校核池；raw/cleaned 预览 |
| `/api/fetch_candidates/<id>/review` | accept 建边+证据，`origin=auto_fetch`；reject 必填 note |
| `/api/corrections` | 提交/列表；reason ≥5 字 |
| `/api/corrections/<id>/review` | adopt 改字段 + 强制降 `待核对`；reject 只改状态 |
| `/api/health` | `db/counts/llm/version/time` |

> 旧 16 接口的详细 JSON 仍以旧 `INTERFACE_CONTRACT.md` 为准；v2 只改 `origin` 与 `verified` 两处。

---

## 6. 状态与“已核对”

- 任何写路径（import / 手动 / 审核采纳 / package）都必须过 `validate_status_rule`：
  - 边标 `已核对` 且 evidence 数 = 0 → `EVIDENCE_REQUIRED`；
  - 边标 `已核对` → 同事务把该边 evidence `verified=1`；
  - 节点标 `已核对` → `source_url` 必须是深链接 + `source_title` 非空；否则 `EVIDENCE_REQUIRED`；
  - 采纳纠错 → 目标状态强制 `待核对`，evidence `verified` 不自动清零（保留历史），但 UI 显示“待重核”。
- 机器置信度不写 `已核对`；只有人工 review 才写。

---

## 7. 导入验收

```bash
BASE=http://127.0.0.1:5000
TOKEN=change-me-before-deploy

# 1. 启动前：141 条
curl -s $BASE/api/stats | python -m json.tool

# 2. 采集台导出 zip 后：
curl -s -X POST $BASE/api/import/package \
  -H "Content-Type: application/zip" \
  -H "X-Import-Token: $TOKEN" \
  --data-binary @package.zip

# 3. 数量增加；新节点/边可查
curl -s "$BASE/api/graph?topic=兰亭" | python -m json.tool
curl -s "$BASE/api/ui/search?q=兰亭" | python -m json.tool

# 4. 状态默认待核对；没有 review 不得出现“已核对”
sqlite3 culture_graph.db "SELECT status, COUNT(*) FROM nodes GROUP BY status;"
```

判定：
- `code=0`，`errors: []`；
- `records` 增加 = 包内 nodes+edges；
- 所有新节点/边 `status=待核对`；
- 若 `review.json` 有 approved，才允许 `已核对`，且 evidence `verified=1`。

---

## 8. 当前状态（如实）

- `backend/server.py` 是**零依赖演示后端**，已实现：
  - `/api/ui/*` 7 个接口；
  - `POST /api/import/package`（zip，含 media 复制、ID 重映射、去重、默认待核对）；
  - legacy 常用：`/api/health`、`/api/stats`、`/api/topics`、`/api/graph`、`/api/evidence`、`/api/nodes`、`/api/edges`、`/api/corrections`、`/api/analyze`（基础）；
  - 静态服务：`frontend/dist` + `/media/`。
- **未实现/简化**：`auto_fetch`（返回 `FETCH_FAILED` 提示用采集台）、`candidates`（空数组）、`fetch_candidates`（空）、`corrections/<id>/review`、完整 networkx 算法、6 张表的 SQLite 持久化（演示后端直接读写 UI JSON）。
- 正式提交仍建议按 `AGENTS.md` 第 5 章生成 **Flask + SQLite** 版本；接口形状与演示后端一致，前端不用改。
- 演示后端导入后默认会同步 `frontend/src/data`（`WENMAI_SYNC_FE=0` 可关）；开发时 Vite HMR 自动刷新，生产需 `pnpm build`。
