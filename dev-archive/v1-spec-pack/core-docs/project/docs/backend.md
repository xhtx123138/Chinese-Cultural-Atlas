# 后端开发文档（docs/backend.md）

> **v1 历史存档（2026-10-19）**：DDL、算法、抓取管线仍有参考价值；v2 增量以 `课题8-v2/docs/04-后端与导入.md` 为准。
> 新开发从 `课题8-v2/AGENTS.md` 开始；数据/接口以 v2 两份契约为准。

> 课题 8　文化主题关联地图　·　目标等级：**挑战层（优秀线）**
> 文档负责人：后端开发（1 人）　·　消费者：Codex（一次性生成项目）
> 版本：v1.0　·　最后更新：2026-10-17
> 上游依据：《总体布局 Prompt》《移动信息化·课堂研讨分组选题说明》

---

## 0. 怎么读这份文档

- **第 3 章（数据库）和第 5 章（接口）是硬约束**，Codex 必须逐字实现，字段名、枚举值、JSON 键不得改写。
- **第 6 章（算法）和第 7 章（抓取管线）是本项目拿"挑战层"的关键**，不是可选项。
- 第 12 章是验收命令，写完后照着敲一遍即知对错。
- 第 14 章是给 Codex 操作员看的差异表：本文件 **新增** 了 `topics`、`evidence` 两张表和 4 个接口，`INTERFACE_CONTRACT.md` 必须同步，否则两份文档打架。

---

## 1. 目标、边界与挑战层得分点

### 1.1 后端在这门课里要证明什么

课程四维度里，后端直接负责 **两维**、间接支撑 **两维**：

| 维度 | 挑战层门槛（原文） | 后端怎么打满 | 代码落点 |
|---|---|---|---|
| 数据规模 | >100 条，**或**可自动化管线持续扩充 | 管线持续扩充 + 种子 120 条 | `auto_fetch.py` |
| 数据真实性 | 抓取→清洗→校核→入库全流程清晰完整 | 原始文本与清洗文本**都留库**，每一步有状态、有操作人、有时间 | `fetch_candidates` 表 |
| 工程深度 | 功能完整 / 界面专业美观 / 技术有创新 | 完整 16 个接口 + 证据链数据模型 | 第 5 章 |
| 智能/算法 | 实现**或**应用某个先进 AI 算法并成功应用 | BM25 中文检索 + 图算法（中心度/社区/关联链/桥边）+ 大模型辅助（人在环） | 第 6 章 |

### 1.2 后端边界

- **只做 HTTP JSON 接口**，不返回 HTML，不管理静态文件（静态页由 Nginx 直接服务）。
- 全部业务错误 **HTTP 200 + `code:1`**，前端只判断 `code`，不判断状态码。
- 单进程单 worker（SQLite 写串行，够用且最稳）。
- **不做用户体系**：本项目无登录，`submitter` / `reviewed_by` 是自由文本（演示时填组员名字）。

### 1.3 依赖预算（轻量服务器 2 核 2G，装多了会 OOM）

```
Flask==3.0.3
flask-cors==4.0.1
requests==2.32.3
networkx==3.3
```

**禁止**引入：`torch` / `sentence-transformers` / `jieba` / `pandas` / `mysql` / `redis`。
理由：中文检索用"字二元组"即可，不需要分词库；2G 内存装不下 torch；SQLite 已够。

---

## 2. 文件清单

```
backend/
├── app.py              # 路由层：16 个接口、统一响应、错误处理、访问日志
├── database.py         # 连接池/建表/事务/查询封装（sqlite3）
├── schema.sql          # 6 张表 DDL + 索引 + 视图（见第 3 章，逐字复制）
├── models.py           # 参数校验 + CRUD（app.py 只做 HTTP 转发）
├── config.py           # 常量：枚举白名单、阈值、路径、开关
├── similarity.py       # BM25 中文检索（字二元组）→ 挑战层"算法"
├── graph_analysis.py   # 中心度/社区/关联链/桥边（networkx）→ 挑战层"算法"
├── llm_assist.py       # DeepSeek API 关系建议（**只建议，不入库**）
├── auto_fetch.py       # 维基文库抓取 → 清洗 → 候选池
├── import_data.py      # data.json 校验 + 事务入库（支持 --dry-run）
├── data.json           # 种子数据（≥120 条 nodes+edges，带 evidence）
├── requirements.txt
├── logs/               # 运行时生成，.gitignore
└── .env.example        # DEEPSEEK_API_KEY 等，**真 key 不进仓库**
```

**为什么比《总体布局 Prompt》多了 5 个文件**：原清单只有 `app.py / database.py / import_data.py / auto_fetch.py / data.json`。多出来的 `schema.sql`（DDL 独立，避免嵌在 Python 字符串里难以审阅）、`models.py`（把校验从路由里剥离，Codex 生成 300 行的 app.py 容易出逻辑漏洞）、以及三个算法/LLM 模块（挑战层要求）是必须的。`config.py` 用来收口所有"魔法值"，防止六个人写的文档各用一套阈值。

---

## 3. 数据库设计（SQLite）

### 3.1 六张表（5 张核心 + 1 张抓取候选池）

**设计要点（三条免踩坑）**

1. **`nodes.source` 改名 `source_url` / `source_title`**。原契约里 `nodes.source` 是"数据出处"，`edges.source` 是"起点节点"，同名不同义，Codex 生成时必串。`edges` 保持 `source` / `target` 不变——因为 ECharts 的 `links` 直接用这两个键，前端零转换。
2. **`evidence` 独立成表，一条边对应多条证据**。"点连线看依据"是课题 8 的核心交互，一个字符串列撑不住"原文 / 著录 / 图版 / 推断"四类依据。
3. **`fetch_candidates` 同时存 `raw_text` 和 `cleaned_text`**。这是"抓取→清洗"这一步的物证，答辩现场能直接翻库证明流程真实，而不是口头说"我们清洗过"。

```sql
-- schema.sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ① 主题表（解决"topic 无处可查"：没有它 /api/graph?topic=兰亭 无法筛）
CREATE TABLE IF NOT EXISTS topics (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,              -- 兰亭
    aliases    TEXT NOT NULL DEFAULT '',          -- 逗号分隔：兰亭序,兰亭集序
    summary    TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT '待核对',
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ② 节点表
CREATE TABLE IF NOT EXISTS nodes (
    id           TEXT PRIMARY KEY,                -- n0001
    topic_id     INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    type         TEXT NOT NULL CHECK (type IN ('文献','书法作品','临本','人物','地点','事件')),
    dynasty      TEXT NOT NULL DEFAULT '',        -- 东晋 / 唐 / 北宋 / 不详
    source_url   TEXT NOT NULL DEFAULT '',        -- 数据出处链接
    source_title TEXT NOT NULL DEFAULT '',        -- 出处名称：《晋书·王羲之传》
    status       TEXT NOT NULL DEFAULT '待核对' CHECK (status IN ('已核对','待核对','存疑')),
    confidence   REAL NOT NULL DEFAULT 0.5,       -- 0~1，人工可调
    note         TEXT NOT NULL DEFAULT '',
    created_by   TEXT NOT NULL DEFAULT 'manual',  -- manual/import/auto_fetch
    created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE (topic_id, name, type)                 -- 同主题下同名同类型不重复
);

-- ③ 边表（source/target 保持原名，与前端 ECharts links 对齐）
CREATE TABLE IF NOT EXISTS edges (
    id         TEXT PRIMARY KEY,                  -- e0001
    topic_id   INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    source     TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    target     TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    relation   TEXT NOT NULL CHECK (relation IN ('创作','临摹','记载','交游','收藏','题跋')),
    evidence   TEXT NOT NULL DEFAULT '',          -- 证据摘要（兼容原契约，真依据在 evidence 表）
    source_url TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT '待核对' CHECK (status IN ('已核对','待核对','存疑')),
    confidence REAL NOT NULL DEFAULT 0.5,
    origin     TEXT NOT NULL DEFAULT 'manual',    -- manual/import/auto_fetch/algorithm/llm
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    CHECK (source <> target)
);

-- ④ 证据表（"点击连线查看依据"的真数据源，一条边可多条）
CREATE TABLE IF NOT EXISTS evidence (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    edge_id      TEXT NOT NULL REFERENCES edges(id) ON DELETE CASCADE,
    quote        TEXT NOT NULL,                   -- 原文片段（必填，不许空）
    source_title TEXT NOT NULL DEFAULT '',        -- 《兰亭集序》
    source_url   TEXT NOT NULL DEFAULT '',
    locator      TEXT NOT NULL DEFAULT '',        -- 卷二·第三行 / 图版 34 / 页 12
    quote_type   TEXT NOT NULL DEFAULT '原文'
                 CHECK (quote_type IN ('原文','著录','图版','推断')),
    similarity   REAL,                            -- BM25 命中分 0~1，算法补的才有值
    verified     INTEGER NOT NULL DEFAULT 0,      -- 1 = 人工看过原文
    created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ⑤ 纠错表（人工纠错闭环，采纳后自动改数据 + 降级待核对）
CREATE TABLE IF NOT EXISTS corrections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT NOT NULL CHECK (target_type IN ('edge','node')),
    target_id   TEXT NOT NULL,
    field       TEXT NOT NULL,                    -- relation/name/type/dynasty/status/evidence/其它
    old_value   TEXT NOT NULL DEFAULT '',
    new_value   TEXT NOT NULL DEFAULT '',
    reason      TEXT NOT NULL,                    -- 必填：为什么要改（文化准确性证据）
    submitter   TEXT NOT NULL DEFAULT 'anonymous',
    status      TEXT NOT NULL DEFAULT '待处理' CHECK (status IN ('待处理','已采纳','已驳回')),
    reviewer    TEXT NOT NULL DEFAULT '',
    review_note TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    reviewed_at TEXT
);

-- ⑥ 抓取候选池（"抓取→清洗→校核→入库"四步的流水账）
CREATE TABLE IF NOT EXISTS fetch_candidates (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword           TEXT NOT NULL,              -- 抓取用的关键词
    source            TEXT NOT NULL DEFAULT 'wikisource',
    page_title        TEXT NOT NULL DEFAULT '',   -- 维基条目名
    source_url        TEXT NOT NULL,
    raw_text          TEXT NOT NULL DEFAULT '',   -- 清洗前
    cleaned_text      TEXT NOT NULL DEFAULT '',   -- 清洗后（保留，供答辩展示）
    hit_terms         TEXT NOT NULL DEFAULT '',   -- 命中的节点名，逗号分隔
    suggested_node_id TEXT NOT NULL DEFAULT '',   -- 算法猜的节点（可空）
    suggested_relation TEXT NOT NULL DEFAULT '',  -- 算法猜的关系（必须在枚举内）
    score             REAL,                       -- BM25 分
    status            TEXT NOT NULL DEFAULT '待校核'
                      CHECK (status IN ('待校核','已入库','已丢弃')),
    reviewer          TEXT NOT NULL DEFAULT '',
    review_note       TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    reviewed_at       TEXT
);

-- 索引（没有这些，100 条时看不出慢，答辩现场点 20 次会卡）
CREATE INDEX IF NOT EXISTS idx_nodes_topic  ON nodes(topic_id);
CREATE INDEX IF NOT EXISTS idx_nodes_type   ON nodes(type);
CREATE INDEX IF NOT EXISTS idx_edges_topic  ON edges(topic_id);
CREATE INDEX IF NOT EXISTS idx_edges_source ON edges(source);
CREATE INDEX IF NOT EXISTS idx_edges_target ON edges(target);
CREATE INDEX IF NOT EXISTS idx_ev_edge      ON evidence(edge_id);
CREATE INDEX IF NOT EXISTS idx_corr_status  ON corrections(status);
CREATE INDEX IF NOT EXISTS idx_fc_status    ON fetch_candidates(status);

-- 统计视图（/api/stats 直接查它，口径全局统一）
CREATE VIEW IF NOT EXISTS v_topic_stats AS
SELECT t.id AS topic_id, t.name AS topic_name,
       (SELECT COUNT(*) FROM nodes n WHERE n.topic_id = t.id) AS node_count,
       (SELECT COUNT(*) FROM edges e WHERE e.topic_id = t.id) AS edge_count,
       (SELECT COUNT(*) FROM nodes n WHERE n.topic_id = t.id AND n.status = '已核对')
     + (SELECT COUNT(*) FROM edges e WHERE e.topic_id = t.id AND e.status = '已核对')
                                                   AS verified_count,
       (SELECT COUNT(*) FROM evidence ev JOIN edges e2 ON ev.edge_id = e2.id
         WHERE e2.topic_id = t.id)                 AS evidence_count
FROM topics t;
```

### 3.2 状态机（防"假已核对"，这一条答辩必讲）

| 触发动作 | status 结果 | 硬约束 |
|---|---|---|
| 新增节点/边（manual / import / 算法 / LLM） | `待核对` | confidence 默认 0.5 |
| 抓取候选被采纳入库 | `待核对` | — |
| 人工在页面点"我已核对原文" | `已核对` | **该边 evidence 数必须 ≥1，否则拒绝（code:1）** |
| 缺少证据、仅凭推测 | `存疑` | 允许入库，前端显示虚线 |
| 采纳一条纠错 | 目标记录降为 `待核对` | 改过就要重核，不允许"改完还是已核对" |

> 校验函数 `validate_status_rule(conn, target_type, target_id, new_status)` 放在 `models.py`，任何写入路径都必须经过它。**这是本项目"数据真实性"维度唯一的硬保证**：不许出现"已核对但查不到依据"的记录。

### 3.3 号码生成

- 节点：`n{4 位序号}`，如 `n0001`；边：`e{4 位序号}`，如 `e0001`。
- 客户端**可以不传 id**，由后端在事务内 `SELECT MAX` + 1 生成；传了则必须全局唯一，重复返回 `code:1 / DUPLICATE`。

---

## 4. 统一响应、错误码与 HTTP 约定

### 4.1 响应信封（**契约不变**）

```json
{ "code": 0, "message": "ok", "data": { } }
```

成功 `code = 0`，失败 `code = 1`，`data` 失败时为 `null` 或错误详情对象。

### 4.2 错误类型放在 `data.error_type` 里，不改 `code` 语义

```json
{ "code": 1,
  "message": "缺少参数 topic",
  "data": { "error_type": "PARAM_MISSING", "field": "topic" } }
```

| error_type | 含义 | 前端处理 |
|---|---|---|
| `PARAM_MISSING` | 必填参数缺失 | 高亮对应输入框 |
| `PARAM_INVALID` | 枚举值不在白名单 / 类型错 | 提示合法值 |
| `NOT_FOUND` | 主题、节点、边不存在 | 显示空态"该主题暂无数据" |
| `DUPLICATE` | id 或重复边 | 提示"已存在" |
| `EVIDENCE_REQUIRED` | 想标已核对但没有依据 | 提示先补证据 |
| `DB_ERROR` | 数据库异常（已写日志） | 通用"服务异常" |
| `FETCH_FAILED` | 外部抓取失败（超时/被限流） | 提示稍后再试 |
| `LLM_UNAVAILABLE` | 大模型关闭或失败（**非致命**） | 静默降级，不弹错 |
| `INTERNAL` | 未捕获异常 | 通用"服务异常" |

### 4.3 HTTP 状态码

- 业务错误：**一律 200**（前端只看 `code`）。
- 路由不存在：404，但 body 仍是上述信封（用 `@app.errorhandler(404)` 包）。
- 未捕获异常：500，body 仍是信封，并写 `ERROR` 日志 + traceback。

### 4.4 统一实现骨架（`app.py` 必须长得像这样）

```python
import time, logging
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})   # 课程演示放开；上线可换白名单

def ok(data=None, message="ok"):
    return jsonify({"code": 0, "message": message, "data": data})

def fail(message, error_type="INTERNAL", field=None, http=200):
    return jsonify({"code": 1, "message": message,
                    "data": {"error_type": error_type, "field": field}}), http

@app.before_request
def _t0():
    request._start = time.time()

@app.after_request
def _log(resp):
    cost = (time.time() - getattr(request, "_start", time.time())) * 1000
    logging.getLogger("access").info(
        "%s %s -> %s %.1fms", request.method, request.full_path, resp.status_code, cost)
    return resp

@app.errorhandler(Exception)
def _on_error(e):
    logging.getLogger("app").exception("unhandled: %s", e)
    return fail("服务器内部错误", "INTERNAL", http=500)
```

`logging` 配置：`RotatingFileHandler("logs/app.log", maxBytes=2_000_000, backupCount=3)`，格式
`%(asctime)s %(levelname)s [%(name)s] %(message)s`，编码 `utf-8`。

---

## 5. 接口规格

> 共 16 个。**P0 = 必须先跑通（原契约 8 个）**；P1 = 挑战层算法；P2 = 抓取校核闭环；P3 = 运维。
> 表中"查表"是 Codex 实现 SQL 时的直接依据；所有返回示例都是**真实字段名**，不得改名。

### P0-1　`GET /api/topics`

返回全部主题（供首页下拉 / 示例词）。

| 查表 | `topics` + `v_topic_stats` |
|---|---|

```json
{"code":0,"message":"ok","data":{
  "topics":[{"id":1,"name":"兰亭","aliases":["兰亭序","兰亭集序"],
             "summary":"永和九年兰亭雅集及其后世书法谱系",
             "status":"已核对","node_count":42,"edge_count":61,
             "verified_ratio":0.63}]}}
```
`verified_ratio = verified_count / max(1, node_count + edge_count)`，保留 2 位小数。
空库返回 `{"topics": []}`，**不报错**。

### P0-2　`GET /api/graph`

| 参数 | 必填 | 说明 |
|---|---|---|
| `topic` | 是 | 主题名或别名，精确匹配优先，其次 `aliases LIKE '%x%'`，再退 `name LIKE '%x%'` |
| `types` | 否 | 逗号分隔，如 `人物,书法作品`，筛节点 |
| `relations` | 否 | 逗号分隔，筛边 |
| `status` | 否 | `已核对` / `待核对` / `存疑` |
| `analyze` | 否 | 默认 `1`，`0` 时不跑图算法（首次加载更快） |

查表：`topics` → `nodes`（按 topic_id）→ `edges`（两端都在节点集内才返回）→ `evidence`（只取 `COUNT`）。

```json
{"code":0,"message":"ok","data":{
  "topic":{"id":1,"name":"兰亭","summary":"..."},
  "nodes":[{"id":"n0001","name":"兰亭集序","type":"书法作品","dynasty":"东晋",
            "status":"已核对","source_url":"https://zh.wikisource.org/wiki/...",
            "source_title":"《晋书·王羲之传》",
            "weight":0.82,"community":0,"evidence_count":3}],
  "edges":[{"id":"e0001","source":"n0001","target":"n0002","relation":"临摹",
            "evidence":"冯承素摹本，世称神龙本","source_url":"...",
            "status":"已核对","confidence":0.9,"origin":"manual","evidence_count":2}],
  "stats":{"node_count":42,"edge_count":61,"verified_ratio":0.63,
           "type_count":{"人物":12,"书法作品":9,"临本":8,"文献":7,"地点":3,"事件":3},
           "relation_count":{"临摹":18,"创作":11,"记载":10,"题跋":9,"收藏":7,"交游":6}}
}}
```

- 主题不存在 → `code:1 / NOT_FOUND`，`message:"主题「XX」暂无数据"`（前端渲染空态）。
- **筛节点时，被筛掉的节点所连的边也要一起去掉**，否则前端出现悬空连线（常见 bug，写死在这里）。
- `weight` / `community` 由 `graph_analysis.py` 计算（第 6.2 节），`analyze=0` 时字段省略。
- 节点必须带 `evidence_count`（= 关联边上的证据总数），前端用它决定节点描边粗细。

### P0-3　`GET /api/evidence/<edge_id>`

| 查表 | `edges` + `evidence` |
|---|---|

```json
{"code":0,"message":"ok","data":{
  "edge":{"id":"e0001","source":"n0001","target":"n0002","relation":"临摹",
          "evidence":"冯承素摹本，世称神龙本","status":"已核对","confidence":0.9},
  "evidence":[
    {"id":1,"quote":"冯承素摹《兰亭集序》，钤神龙半印，世称神龙本。",
     "source_title":"《石渠宝笈》","source_url":"https://...","locator":"卷三",
     "quote_type":"著录","similarity":null,"verified":1},
    {"id":2,"quote":"……","source_title":"故宫博物院数字文物库","source_url":"https://...",
     "locator":"图版 34","quote_type":"图版","similarity":null,"verified":0}
  ],
  "chain":[
    {"edge_id":"e0001","relation":"临摹","from":"兰亭集序","to":"神龙本"}
  ],
  "tag":"依据充分"
}}
```

- 边不存在 → `NOT_FOUND`。
- `evidence` 为空数组时 `tag` 为 `"暂无依据"`（前端显示灰字，**不许编造依据**）。
- `chain`：若该边两端存在多条边，返回两端之间所有边的列表，用于解释"为什么这两个点连着"。
- `tag` 规则：证据 ≥2 条且至少 1 条 `verified=1` → `依据充分`；1 条 → `单一依据`；0 条 → `暂无依据`。

### P0-4　`POST /api/corrections`

请求：
```json
{"target_type":"edge","target_id":"e0001","field":"relation",
 "old_value":"临摹","new_value":"收藏","reason":"《宣和画谱》著录为内府收藏，非临摹",
 "submitter":"张三"}
```
校验（逐条，任一失败即 `code:1`）：
1. `target_type ∈ {edge,node}`；2. 目标记录存在；3. `field` 在白名单内
（node: `name/type/dynasty/status/source_url/source_title`；edge: `relation/status/evidence/source_url`）；
4. `reason` 非空且 ≥5 字（**故意设卡**：没有理由的纠错不入库）；
5. `new_value` 非空；`relation`/`type`/`status` 类字段必须命中枚举白名单。

成功：`data:{"id":7,"status":"待处理"}`。查表：`corrections`。

- `POST /api/corrections/<id>/review`（P2 配套）：`{"action":"adopt","reviewer":"李四","review_note":"已核原书"}`
  - `adopt`：事务内 `UPDATE` 目标字段 → 目标 `status` 强制改 `待核对` → corrections 置 `已采纳`。
  - `reject`：只置 `已驳回`。
  - 已处理的纠错再次 review → `PARAM_INVALID`（防重复改）。
- `GET /api/corrections?status=待处理`：列表，供前端"纠错记录"页。

### P0-5　`POST /api/nodes`

```json
{"topic":"兰亭","name":"定武本","type":"临本","dynasty":"北宋",
 "source_url":"https://...","source_title":"《兰亭考》","status":"待核对","note":""}
```
- `topic` 不存在时**自动创建**主题（`name=topic`，`status=待核对`）——避免前端"必须先建主题"的死锁。
- `type` 必须在枚举内；`status` 必须在枚举内，默认 `待核对`。
- 同主题同名同类型已存在 → `DUPLICATE`，返回已有 id。
- 成功：`data:{"id":"n0043","status":"待核对"}`。

### P0-6　`POST /api/edges`

```json
{"topic":"兰亭","source":"n0001","target":"n0002","relation":"临摹",
 "evidence":"冯承素摹本，世称神龙本","source_url":"https://...",
 "status":"待核对","confidence":0.7,
 "evidence_list":[
   {"quote":"……","source_title":"《石渠宝笈》","source_url":"https://...",
    "locator":"卷三","quote_type":"著录"}
 ]}
```
- `source` / `target` 必须存在；相等 → `PARAM_INVALID`；`relation` 必须命中枚举。
- 同 (source,target,relation) 已存在 → `DUPLICATE`。
- **`evidence_list` 与边在同一事务内写入**（前端一次请求即完成"加关系+贴依据"）。
- `status="已核对"` 时若 `evidence_list` 为空且 `evidence` 为空 → `EVIDENCE_REQUIRED`。
- 成功：`data:{"id":"e0062","evidence_ids":[11,12]}`。

### P0-7　`POST /api/import`

`Content-Type: application/json`，body 即 `data.json` 的结构（第 8 章），`?dry_run=1` 只校验不写库。

```json
{"code":0,"message":"导入完成","data":{
  "dry_run":false,
  "inserted":{"topics":1,"nodes":42,"edges":61,"evidence":88},
  "updated":{"nodes":3,"edges":2},
  "skipped":0,"errors":[]}}
```
- 校验不通过：`code:1`，`data.errors` 是数组，每条 `{"table":"edges","id":"e0007","reason":"source 不存在: n9999"}`，**全量导入是事务性的：一条错，整批不落库**。
- id 冲突时执行 upsert（`ON CONFLICT(id) DO UPDATE`），但已核对记录被覆盖时，`status` 降级 `待核对`。

### P0-8　`POST /api/auto_fetch`

```json
{"topic":"兰亭","keyword":"兰亭集序","source":"wikisource","limit":8}
```
- `limit` 上限 20（服务器 2C2G，别一次抓太多）；单次请求总超时 15s。
- 流程见第 7 章：搜索 → 取正文 → 清洗 → 分句 → BM25 打分 → 写 `fetch_candidates`（`status=待校核`）。
- 成功：`data:{"fetched":6,"candidates":[{"id":31,"score":0.71,"title":"兰亭集序"}]}`
- 网络失败/超时 → `FETCH_FAILED`，`message` 里带原始异常摘要；**不抛 500**。

### P1-1　`GET /api/analyze`（挑战层：图算法）

| 参数 | 说明 |
|---|---|
| `topic` | 必填 |
| `metric` | `all`（默认）/ `centrality` / `community` / `path` / `bridges` |
| `from` `to` | `metric=path` 时必填，节点 id |

```json
{"code":0,"message":"ok","data":{
  "centrality":[{"id":"n0001","name":"兰亭集序","degree":0.71,"betweenness":0.43,"weight":0.86}],
  "communities":[{"community_id":0,"label":"书法作品·东晋","node_ids":["n0001","n0002"]}],
  "bridges":[["e0003","e0011"]],
  "path":{"from":"n0002","to":"n0010","length":3,
          "hops":[{"edge_id":"e0001","relation":"临摹","from":"兰亭集序","to":"神龙本"},
                  {"edge_id":"e0019","relation":"收藏","from":"神龙本","to":"清内府"}]},
  "isolated":["n0038"]
}}
```
- 两点不连通 → `path.length = 0`，`hops = []`，`message:"两节点之间暂未发现关联链"`（不是错误）。
- 社区 `label` 生成规则：社区内出现最多的 `type` + 最早 `dynasty`，拼成 `人物·东晋`；dynasty 全空则只写 type。

### P1-2　`GET /api/candidates`（挑战层：检索算法 + LLM 建议）

| 参数 | 说明 |
|---|---|
| `topic` | 必填 |
| `limit` | 默认 10，上限 30 |
| `use_llm` | 默认 0，1 时追加 LLM 建议（需服务端已配 key） |

用途：给"缺证据的边"和"可能该连但没连的点对"出**可解释的建议**，人工看着办。

```json
{"code":0,"message":"ok","data":{
  "missing_evidence":[
    {"edge_id":"e0009","relation":"题跋","score":0.44,
     "hit":{"quote":"……","source_title":"《兰亭考》","source_url":"...","locator":"卷五"},
     "suggestion":"该边 0 条证据，此段最相关，建议人工核对后补为证据"}],
  "suggested_edges":[
    {"source":"n0012","target":"n0004","relation":"交游","score":0.38,
     "origin":"algorithm","quote":"……","reason":"同段落共现 + 关键词『同游』"}],
  "llm_suggestions":[
    {"source":"n0012","target":"n0004","relation":"交游","confidence":0.6,
     "quote":"……","reason":"AI 建议：两人在地点 X 同时出现",
     "warning":"AI 建议，未经核实，采纳前必须查原文"}]
}}
```
- 全部建议 **只读**，采纳一律走 `POST /api/edges`（人在环，绝不自动写库）。
- `use_llm=1` 但服务端没配 key → `llm_suggestions: []` + `message` 提示降级，**仍返回 code:0**（LLM 是加分项，不能成为单点故障）。

### P1-3　`GET /api/stats`（给 PPT「数据来源与规模」页直接供数）

```json
{"code":0,"message":"ok","data":{
  "total":{"nodes":88,"edges":104,"records":192,"evidence":210,
           "verified":128,"verified_ratio":0.67},
  "by_topic":[{"topic_id":1,"topic_name":"兰亭","node_count":42,"edge_count":61,
               "verified_ratio":0.63,"evidence_count":96}],
  "by_source":{"zh.wikisource.org":120,"g2.ltfc.net":38,"digicol.dpm.org.cn":34},
  "by_status":{"已核对":128,"待核对":44,"存疑":20},
  "by_origin":{"manual":96,"import":52,"auto_fetch":28,"algorithm":12,"llm":4},
  "target":{"count_ok":true,"verified_ok":true,
            "note":"挑战层：记录数>100 且 已核对>60%"},
  "fetch":{"pending":7,"accepted":28,"rejected":11}}}
```
**考核口径写死**：`records = nodes + edges`；`verified_ratio = verified / max(1, records)`；
`count_ok = records > 100`；`verified_ok = verified_ratio > 0.60`。

### P2-1　`GET /api/fetch_candidates` / `POST /api/fetch_candidates/<id>/review`

```json
{"status":"待校核","topic":"兰亭"}
```
返回候选列表，**同时给出 raw 与 cleaned 的前 200 字**，让人一眼看出清洗做了什么：
```json
{"code":0,"message":"ok","data":{"candidates":[
  {"id":31,"keyword":"兰亭集序","page_title":"兰亭集序","source_url":"https://...",
   "score":0.71,"hit_terms":"兰亭集序,王羲之","suggested_relation":"记载",
   "raw_preview":"{{header|title=兰亭集序}}\n兰亭集序 王羲之 永和九年……",
   "cleaned_preview":"兰亭集序 王羲之 永和九年，岁在癸丑，暮春之初……",
   "status":"待校核","created_at":"2026-10-17 21:03:11"}]}}
```
review：
```json
{"action":"accept","node_id":"n0001","target_id":"n0005","relation":"记载",
 "reviewer":"王五","review_note":"原文确为《晋书》所载"}
```
- `accept` → 事务内建 `edges`（`status=待核对`,`origin=auto_fetch`）+ `evidence`（`quote=cleaned_text` 截取命中句，`quote_type=原文`）+ 候选置 `已入库`。
- `reject` → 候选置 `已丢弃`，`review_note` 必填（**"为什么不要"也是数据质量证据**）。

### P2-2　`GET /api/corrections`　→ 见 P0-4 配套。

### P3-1　`GET /api/health`

```json
{"code":0,"message":"ok","data":{"db":"ok","counts":{"topics":1,"nodes":88,"edges":104},
 "llm":"off","version":"1.0.0","time":"2026-10-17 22:10:00"}}
```
部署排查第一条命令；Nginx 反代坏了也能用它区分"后端挂了"还是"转发错了"。

### P3-2　`OPTIONS /api/*`　由 `flask-cors` 自动处理，不手写。

---

## 6. 算法设计（挑战层"智能/算法"维度的本体）

### 6.1 `similarity.py` —— 中文 BM25（字二元组，零分词依赖）

```python
def tokenize(text: str) -> list[str]:
    """中文按二元组切分：'永和九年' -> ['永和','和九','九年']"""
    s = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text or "")
    return [s[i:i + 2] for i in range(len(s) - 1)] if len(s) > 1 else ([s] if s else [])

def bm25_score(query: str, docs: list[str], k1=1.5, b=0.75) -> list[float]:
    """对 docs 里每篇算 BM25 分；返回与 docs 等长的列表"""
    # 标准 BM25：idf = ln(1 + (N - df + 0.5) / (df + 0.5))
    # tf 饱和项 k1、长度归一 b；avgdl 用这批 docs 的平均长度

def norm(raw: float, k: float = 6.0) -> float:
    """把原始 BM25 分压到 0~1，便于前端展示与设阈值：raw/(raw+k)"""
    return round(raw / (raw + k), 3) if raw > 0 else 0.0
```

- **不用 jieba**：单字二元组对"永和九年 / 兰亭集序 / 冯承素"这类专名召回足够，且零依赖、可解释。
- 阈值 `MIN_SCORE = 0.30` 放 `config.py`。该值须在种子数据上实测一遍再定，**实测值写进 `docs/data.md`**（这一条本身就是答辩材料：阈值不是拍脑袋定的）。
- 语料来源（按优先级）：`evidence.quote` → `fetch_candidates.cleaned_text` → `nodes.name + dynasty + note`。

### 6.2 `graph_analysis.py` —— 图算法（networkx）

| 函数 | 实现 | 输出用途 |
|---|---|---|
| `build_graph(nodes, edges)` | `nx.Graph()`（无向，因为"关联"无方向） | 基础图 |
| `centrality(g)` | `nx.degree_centrality` + `nx.betweenness_centrality` | `weight = 0.6*degree + 0.4*betweenness`，前端节点大小 |
| `communities(g)` | `nx.community.louvain_communities(g, seed=42)` | 前端按社区分色；**必须带 seed**，否则每次刷新颜色都变，答辩现场翻车 |
| `bridges(g)` | `nx.bridges(g)` → **必须转回边 id** | 找出"一删就断"的桥边，前端用粗线+警示色+箭头标（**不用虚线**），答辩讲"哪条依据最脆弱" |
| `path_between(g, a, b)` | `nx.shortest_path` → 回填每跳的 relation | "这两个东西为什么相关"的关联链 |
| `isolated(g)` | 度为 0 的节点 | 提醒数据组：这些是孤岛；前端灰显标"未关联"，**不许 filter 掉** |

- 节点数 < 500，全部实时算，不缓存；单主题请求耗时目标 < 60ms。
- 图不连通时 `bridges` 只对每个连通分量内部求，不要抛异常。
- **`bridges` 的返回值必须是「边 id」，不是节点对。** `nx.bridges(g)` 原生返回的是 `(u, v)` 节点元组，而接口契约（`INTERFACE_CONTRACT.md` §3.10）规定 `bridges: [["e0003","e0011"]]` 是边 id 的二维数组。实现时建一张 `(min(u,v), max(u,v)) -> [edge_id...]` 的索引反查；同一对节点之间有多条边时**全部返回**（它们都是桥）。这一步做错，前端高亮会全指到不存在的边，`bridgeSet` 永远为空——**联调第一件事就是 `console.log` 这个字段**。
- `weight` 归一化：除以本主题内最大值，落在 0~1。

### 6.3 `llm_assist.py` —— DeepSeek 辅助（**只建议，永不入库**）

```python
def suggest_relation(quote: str, name_a: str, name_b: str, topic: str) -> dict | None:
    """成功返回 {"relation","confidence","reason","quote"}；失败返回 None，绝不抛异常"""
```

- 端点 `https://api.deepseek.com/chat/completions`，`model="deepseek-chat"`，`timeout=10`，重试 1 次。
- Key 读 `os.environ["DEEPSEEK_API_KEY"]`；**严禁写死在代码里**（公网仓库泄露 = 欠费）。
- 开关 `LLM_ENABLED`（默认 `0`）。关闭时接口照常工作，`llm_suggestions: []`。
- `system` prompt 要求**只输出 JSON**，并硬性规定 `relation` 只能取六个值之一；返回值凡不在枚举内 → 丢弃并 `log.warning`。
- 频控：进程内计数，每主题每天 ≤ 20 次，超限直接返回 `None`（控成本）。
- **人在环**：结果只出现在 `/api/candidates` 的 `llm_suggestions`，且每条必带 `warning` 字段。采纳必须人工点"加为边"，接口为 `POST /api/edges`，`origin` 记 `llm`。这一句答辩一定要讲，评审最关心"AI 会不会瞎编"。

---

## 7. 自动抓取管线（`auto_fetch.py`）—— 挑战层"数据规模 + 真实性"两维的引擎

### 7.1 四步流水线（每步都留痕，缺一步就掉维度）

| 步骤 | 具体动作 | 落库痕迹 |
|---|---|---|
| ① 抓取 | 维基文库 API：`list=search` 拿条目名 → `prop=extracts&explaintext=1` 拿正文 | `raw_text` 原样存 |
| ② 清洗 | 去 `{{模板}}`、`[[File:...]]`、`<ref>`、脚注 `[1]`、多余空白；按 `。！？` 切 60~300 字段；<40 字丢弃 | `cleaned_text` 存 |
| ③ 校核 | 人工在页面看 `raw_preview` vs `cleaned_preview`，accept / reject | `status`、`reviewer`、`reviewed_at` |
| ④ 入库 | accept 时建边 + 证据 | `edges.origin=auto_fetch`、`evidence` 行 |

### 7.2 关键实现约束

```python
WIKI_API = "https://zh.wikisource.org/w/api.php"
UA = {"User-Agent": "CulturalGraphCourseProject/1.0 (student project; contact: team@example.com)"}
```

- **必须带 UA**：维基对无 UA 请求可能 403，这是部署后最常见的坑。
- 每次请求 `sleep(1.0)`；`limit` 默认 5，上限 20；整体 try/except 包住，失败返回 `FETCH_FAILED` 而非 500。
- 只抓"正文"，不抓模板页；`explaintext=1` 已经有纯文本，但维基仍会混入 `== 标题 ==`，清洗规则里加一条"删除 `==...==` 行"。
- **离线兜底**：`data.json` 里带 `offline_fetch_samples`，网络不通时 `source="offline"` 走样例，保证课堂演示不断链（教室 WiFi 是不可控变量）。
- 抓到的东西**一律进 `fetch_candidates`，绝不直接写 `edges`**。这条是"人在环"的底线，也是评审必问的点。

### 7.3 清洗函数签名（Codex 按此实现）

```python
def clean_text(raw: str) -> str: ...
def split_sentences(text: str, lo=60, hi=300) -> list[str]: ...
def extract_hits(text: str, node_names: list[str]) -> list[str]: ...
def guess_relation(text: str) -> str | None:
    """关键词 → 关系：临/摹/拓/石本→临摹；藏/内府/钤印→收藏；跋/题→题跋；
       交游/同游/雅集→交游；作/撰/书→创作；记/载/著录→记载。多命中取最先出现的。"""
```

---

## 8. `data.json` 结构与导入校验（`import_data.py`）

```json
{
  "topics": [{"name":"兰亭","aliases":["兰亭序","兰亭集序"],"summary":"永和九年兰亭雅集及其后世书法谱系"}],
  "nodes": [
    {"id":"n0001","topic":"兰亭","name":"兰亭集序","type":"书法作品","dynasty":"东晋",
     "source_url":"https://zh.wikisource.org/wiki/晋書/卷080",
     "source_title":"《晋书·王羲之传》","status":"已核对","confidence":0.95,"note":"行书，28 行 324 字"}
  ],
  "edges": [
    {"id":"e0001","topic":"兰亭","source":"n0001","target":"n0002","relation":"临摹",
     "evidence":"冯承素摹本，世称神龙本","source_url":"https://digicol.dpm.org.cn/...",
     "status":"已核对","confidence":0.9,
     "evidence_list":[
       {"quote":"冯承素摹《兰亭集序》，钤神龙半印，世称神龙本。",
        "source_title":"《石渠宝笈》","source_url":"https://...","locator":"卷三",
        "quote_type":"著录"}]}
  ]
}
```

> 上面只是**字段示范**，具体人物、年代、著录以 `docs/data.md` 为准（数据负责人复核）。本文件不承担史实责任。

`import_data.py` 校验清单（**任一不过 → 整批回滚**）：

1. `topic` / `name` / `type` / `relation` / `status` 非空；
2. `type`、`relation`、`status`、`quote_type` 命中枚举白名单（`config.py` 单一来源）；
3. `id` 格式 `n\d{4}` / `e\d{4}`，且不重复；
4. `edges.source` / `edges.target` 必须存在于 `nodes`（同批次或库内）；
5. `source != target`；
6. `status="已核对"` 的边必须有 `evidence_list` 或 `evidence`；
7. `evidence_list[].quote` 非空。

用法：
```bash
python3 import_data.py --file data.json --dry-run     # 只校验，打印 errors
python3 import_data.py --file data.json               # 真导入（单事务）
```

---

## 9. 异常处理与日志（课程要求逐条对应）

| 场景 | 处理 |
|---|---|
| 参数缺失/枚举错 | `code:1` + `error_type`，**不写 ERROR 日志**（客户端问题，写 WARNING） |
| 记录不存在 | `code:1 / NOT_FOUND` |
| SQLite 锁（多请求并发写） | `busy_timeout=5000` + 捕获 `sqlite3.OperationalError` 重试 1 次，仍失败 `DB_ERROR` |
| 抓取超时/403 | `FETCH_FAILED`，记 `WARNING` + 原始异常摘要，**不记 traceback**（避免日志刷爆） |
| LLM 失败 | 静默降级 `None`，记 `INFO` |
| 未捕获异常 | `errorhandler` 兜底 → `INTERNAL`，记 `ERROR` + `traceback.format_exc()` |
| 慢请求 | `after_request` 里 >1000ms 记 `WARNING slow: GET /api/graph 1240ms` |

日志分级原则：**客户端错误不进日志正文，服务端错误必定带 traceback。**

---

## 10. 跨域与安全

- `flask-cors` 只对 `/api/*` 放开（`origins="*"` 便于课程演示；第 12 章给出上线收紧写法）。
- **写接口不做鉴权**（课程无登录），但必须做三件事：
  1. 请求体 ≤ 1MB（`app.config["MAX_CONTENT_LENGTH"]`）；
  2. 所有 SQL 用参数化 `?`，**禁止 f-string 拼 SQL**；
  3. `POST /api/import` 加一次性口令 `IMPORT_TOKEN`（环境变量，header `X-Import-Token`），防公网上被人一键重置数据。
- 返回给前端的数据**不得包含** `DEEPSEEK_API_KEY`、服务器绝对路径、`traceback`。

---

## 11. 部署与运行约束（配合 `docs/deploy.md`）

```bash
# 生成环境变量
cp .env.example .env && vi .env          # 填 DEEPSEEK_API_KEY（可选）、IMPORT_TOKEN

# 首次建库 + 导种子数据
python3 -m database --init
python3 import_data.py --file data.json --dry-run && python3 import_data.py --file data.json

# 启动（单进程，绑 127.0.0.1，只让 Nginx 转发进来）
nohup python3 app.py > logs/run.out 2>&1 &
```

`app.py` 末尾：

```python
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
```

- **必须 `127.0.0.1`**：绑 `0.0.0.0` 会让 5000 端口直接暴露公网，绕过 Nginx 的 `/api/` 路径规则（常见安全事故，写死在这里）。
- `threaded=True` 但 SQLite 写仍是串行——`database.py` 里连接用 `check_same_thread=False` + 每次请求独立连接，**不要跨线程复用连接对象**。
- `PRAGMA journal_mode=WAL` 必须在建库时执行一次（WAL 是持久属性），否则读并发会锁。

---

## 12. 验收清单（写完照着敲，全绿才算交付）

```bash
BASE=http://127.0.0.1:5000

# 1 健康检查
curl -s $BASE/api/health
# 期望 data.db = "ok"

# 2 主题列表
curl -s $BASE/api/topics
# 期望 topics 非空、verified_ratio 有值

# 3 关系图
curl -s "$BASE/api/graph?topic=兰亭"
# 期望 nodes/edges 非空，edges 两端 id 都在 nodes 里（无悬空边）

# 4 不存在主题（关键负例）
curl -s "$BASE/api/graph?topic=不存在的主题"
# 期望 code=1, error_type=NOT_FOUND, HTTP 200

# 5 依据
curl -s $BASE/api/evidence/e0001
# 期望 evidence 数组 + tag

# 6 提交纠错（reason 只有 2 字，应被拒）
curl -s -X POST $BASE/api/corrections -H "Content-Type: application/json" \
  -d '{"target_type":"edge","target_id":"e0001","field":"relation","new_value":"收藏","reason":"错了"}'
# 期望 code=1, error_type=PARAM_INVALID

# 7 加节点 + 加边（带证据）
curl -s -X POST $BASE/api/nodes -H "Content-Type: application/json" \
  -d '{"topic":"兰亭","name":"测试节点","type":"人物"}'
curl -s -X POST $BASE/api/edges -H "Content-Type: application/json" \
  -d '{"topic":"兰亭","source":"n0001","target":"<上一步id>","relation":"交游",
       "evidence_list":[{"quote":"测试引文","source_title":"测试","quote_type":"推断"}]}'

# 8 已核对但没证据 → 必须被拒
curl -s -X POST $BASE/api/edges -H "Content-Type: application/json" \
  -d '{"topic":"兰亭","source":"n0001","target":"n0002","relation":"收藏","status":"已核对"}'
# 期望 code=1, error_type=EVIDENCE_REQUIRED

# 9 图算法
curl -s "$BASE/api/analyze?topic=兰亭&metric=all"
# 期望 centrality/communities 都有数据

# 10 候选建议（不配 LLM key 也必须 200）
curl -s "$BASE/api/candidates?topic=兰亭&use_llm=1"
# 期望 code=0，llm_suggestions 可为 []

# 11 统计（PPT 供数）
curl -s $BASE/api/stats
# 期望 target.count_ok / verified_ok 两个布尔

# 12 抓取（网络不通时返回 FETCH_FAILED，不是 500）
curl -s -X POST $BASE/api/auto_fetch -H "Content-Type: application/json" \
  -d '{"topic":"兰亭","keyword":"兰亭集序","limit":3}'

# 13 导入 dry-run
curl -s -X POST "$BASE/api/import?dry_run=1" -H "Content-Type: application/json" \
  -H "X-Import-Token: $IMPORT_TOKEN" -d @data.json
# 期望 errors: [] 且 inserted 数字与 data.json 一致

# 14 跨域预检
curl -s -i -X OPTIONS $BASE/api/graph -H "Origin: http://example.com" \
  -H "Access-Control-Request-Method: GET" | findstr /i "access-control"
```

**同时必检**（人工看）：
- `logs/app.log` 有访问记录、有耗时，且**没有** SQL 明文拼接痕迹；
- 服务器上 `python3 app.py` 杀掉后重启，数据仍在（证明落盘）；
- `git status` 里**没有** `.env`、`logs/`、`*.db`。

---

## 13. 数据契约摘要（给前端 / 数据组对齐用，改这里必须三方同步）

| 项 | 取值 |
|---|---|
| 统一信封 | `{code, message, data}`，`code=0` 成功 |
| `node.type` | 文献、书法作品、临本、人物、地点、事件 |
| `edge.relation` | 创作、临摹、记载、交游、收藏、题跋 |
| `status`（nodes / edges） | 已核对、待核对、存疑 |
| `corrections.status` | 待处理、已采纳、已驳回 |
| `fetch_candidates.status` | 待校核、已入库、已丢弃 |
| `quote_type` | 原文、著录、图版、推断 |
| `origin` | manual、import、auto_fetch、algorithm、llm |
| 节点字段 | `id, topic_id, name, type, dynasty, source_url, source_title, status, confidence, note` |
| 边字段 | `id, topic_id, source, target, relation, evidence, source_url, status, confidence, origin` |
| 证据字段 | `id, edge_id, quote, source_title, source_url, locator, quote_type, similarity, verified` |
| 错误类型 | 见第 4.2 节 |

---

## 14. 与 `INTERFACE_CONTRACT.md` 的差异（交给 Codex 操作员合并）

| 项 | 原契约 | 本文档 | 原因 |
|---|---|---|---|
| 节点出处字段 | `nodes.source` | `source_url` + `source_title` | 与 `edges.source`（起点节点）同名冲突，必串 |
| 依据字段 | `edges.evidence`（单字符串） | 保留为摘要 + 新增 `evidence` 表（一对多） | "点连线看依据"要分原文/著录/图版/推断四类 |
| 主题 | 无 | 新增 `topics` 表；`/api/graph` 支持别名与模糊 | 否则 `topic=兰亭` 无从筛选 |
| 新接口 | — | `/api/analyze`、`/api/candidates`、`/api/stats`、`/api/health`、`/api/fetch_candidates`(+review)、`/api/corrections/<id>/review` | 挑战层算法维度 + 抓取校核闭环 + PPT 供数 |
| `/api/graph` 参数 | 仅 `topic` | 加 `types` `relations` `status` `analyze` | 测试用例里有"筛选"，原契约漏了 |
| 错误表达 | `{code:1, message, data:null}` | `data` 改为 `{error_type, field}` | 前端要能区分"参数错"和"服务挂了" |

> 合并原则：**字段名以本文档为准，`code`/`message`/`data` 信封以《总体布局 Prompt》为准。** 两处冲突时，先改契约文件，再让 Codex 生成。

---

## 15. 自检：这份文档够不够 Codex 一次生成？

逐项回答《总体布局 Prompt》里的 6 条要求：

| 要求 | 本文档落点 | 够不够 |
|---|---|---|
| ① 文件清单 | 第 2 章，逐个文件写职责 | 够 |
| ② 三张表字段 | 第 3 章 DDL 逐字可执行，扩到 6 张 | 够（且给出扩容理由） |
| ③ 每个接口怎么实现（输入/输出/查哪张表） | 第 5 章 16 个接口，均含查表与真实 JSON | 够 |
| ④ 异常处理 + 日志 | 第 4、9 章，错误类型表 + 日志分级 | 够 |
| ⑤ 跨域 | 第 10 章 `flask-cors` 精确到 `resources=` | 够 |
| ⑥ `auto_fetch.py` 空函数 + 注释 | **不适用**：挑战层要求真管线，见第 7 章 | 已升级（原要求会导致掉维度） |

**仍需其他文档补的（不归后端）**：真实史料与来源 URL（`data.md`）、界面视觉规范与交互（`frontend.md`）、Nginx 配置与服务器步骤（`deploy.md`）、测试用例（`test.md`）。

**Codex 生成顺序建议（一次生成 ≠ 一个 prompt 出全部）**：
1. `schema.sql` + `database.py` + `config.py`（能建库）
2. `models.py` + `app.py` 的 P0 接口（能跑通主流程）
3. `import_data.py` + `data.json`（有数据可看）
4. `graph_analysis.py` + `similarity.py`（算法维度）
5. `auto_fetch.py`（规模与真实性维度）
6. `llm_assist.py`（加分项，最后做，可随时砍）

---

## 附录 A　本文档的 Prompt Log（供 `test.md` 汇总，≥5 条中的后端部分）

| # | 时间 | 谁问 | 提问原话（摘要） | AI 给了什么 | 我们怎么核验 | 最终结果 |
|---|---|---|---|---|---|---|
| 1 | 10-17 22:42 | 后端 | 把《总体布局 Prompt》当共同上下文，问"现有方案能不能到挑战层" | 指出四维度里"智能/算法"为空白，最多 2 维达标 | 逐条对照课程文件 2.1 表格原文 | 采纳，决定补算法 |
| 2 | 10-17 22:55 | 后端 | "我负责后端，要写 docs/backend.md，目标挑战层" | 初版含 3 张表 + 8 接口 | 对照课程"数据真实性"要求 | 否决：抓取无留痕，必须加 `fetch_candidates` |
| 3 | 10-17 23:10 | 后端 | "表结构要能表达一条边多条证据" | 提出 `evidence` 表 + `quote_type` 四分类 | 用"神龙本"这条边手工推演 JSON | 采纳 |
| 4 | 10-17 23:20 | 后端 | "字段名 edges.source 和 nodes.source 会不会冲突" | 承认会串，给出 `source_url` 改名方案 | 写了 3 个易混 SQL 验证 | 采纳，进差异表 |
| 5 | 10-17 23:35 | 后端 | "算法选纯本地还是加大模型" | 给 A/B/C 三档 + 各自风险 | 按 2C2G 服务器与现场网络评估 | 选 B（A + LLM 可选降级） |

---

## 附录 B　`.env.example`

```ini
# 大模型（可选，不填则自动降级，不影响主流程）
DEEPSEEK_API_KEY=
LLM_ENABLED=0
LLM_MODEL=deepseek-chat
LLM_DAILY_LIMIT=20

# 导入口令（公网必需）
IMPORT_TOKEN=change-me-before-deploy

# 运行参数
DB_PATH=./culture_graph.db
LOG_LEVEL=INFO
MIN_SCORE=0.30
```
