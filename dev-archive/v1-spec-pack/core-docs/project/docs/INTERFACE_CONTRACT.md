# 接口约定 INTERFACE_CONTRACT

> **v1 历史存档（2026-10-19）**：16 个 legacy 接口仍保留；但 v2 新增了 7 个 `/api/ui/*` 与 `POST /api/import/package`。
> 新开发以 `课题8-v2/docs/02-接口契约-v2.md` 为准；本文件只用于查 legacy 细节。

> 课题 8　文化主题关联地图　·　版本 v1.0（2026-10-17）
> 维护人：Codex 操作员　·　权威来源：`docs/backend.md`
> 读者：前端、后端、数据、测试、以及最终生成代码的 Codex

---

## 0. 一句话说明这份文档管什么

**前端问什么、后端答什么，全写在这里。** 两边不用聊天、不用看对方代码，照着这份文档各写各的，接起来就能跑。

三条铁律：

1. **名字不能改。** 字段名、接口路径、枚举值，一个字都不许自己发明。觉得不合理可以提，改了要三方同步（前端 / 后端 / 数据）并升版本号。
2. **只看 `code`，不看 HTTP 状态码。** 后端出错也返回 HTTP 200，`code=1` 才算失败。
3. **题目里没有的字段，不要往接口里加。** 加字段要改这份文档，`docs/backend.md` 的差异表（第 14 章）已经记了一轮，别再悄悄加。

---

## 1. 全局约定

### 1.1 地址

| 环境 | 前端访问地址 |
|---|---|
| 本机开发 | `http://127.0.0.1:5000/api/...` |
| 服务器 | `http://<服务器IP>/api/...` |

前端代码里**只写 `/api/...` 相对路径**，不要写死 `127.0.0.1:5000`。否则一上服务器就全白屏（这是部署环节最常见的错误，`docs/deploy.md` 会再提一次）。

### 1.2 响应信封（所有接口长一个样）

```json
{ "code": 0, "message": "ok", "data": { } }
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `code` | int | **0 = 成功，1 = 失败**。只有这两个值 |
| `message` | string | 给人看的一句话。成功时固定 `"ok"`，失败时写原因（中文） |
| `data` | object / null | 成功时装数据；失败时装 `{error_type, field}` |

### 1.3 失败长什么样

```json
{ "code": 1,
  "message": "缺少参数 topic",
  "data": { "error_type": "PARAM_MISSING", "field": "topic" } }
```

`error_type` 的取值只有这 9 个，前端按它决定怎么提示：

| error_type | 什么时候出现 | 前端怎么办 |
|---|---|---|
| `PARAM_MISSING` | 必填参数没传 | 红框高亮 `field` 指定的输入框 |
| `PARAM_INVALID` | 枚举值不对 / 类型不对 / 理由太短 | 提示合法取值 |
| `NOT_FOUND` | 主题、节点、边不存在 | 显示空态："该主题暂无数据" |
| `DUPLICATE` | id 重复、同一条边重复添加 | 提示"已存在"，并把已有 id 显示出来 |
| `EVIDENCE_REQUIRED` | 想标"已核对"但没给依据 | 提示"请先补充依据" |
| `DB_ERROR` | 数据库出错（后端已记日志） | 通用"服务异常，请稍后再试" |
| `FETCH_FAILED` | 外部抓取失败（超时 / 403） | 提示"抓取失败，可稍后重试或手动添加" |
| `LLM_UNAVAILABLE` | 大模型没开或调用失败 | **不弹错误**，静默降级 |
| `INTERNAL` | 后端没料到的异常 | 通用"服务异常" |

### 1.4 五个枚举（写死，不许扩）

```
node.type      : 文献 | 书法作品 | 临本 | 人物 | 地点 | 事件
edge.relation  : 创作 | 临摹 | 记载 | 交游 | 收藏 | 题跋
status         : 已核对 | 待核对 | 存疑
quote_type     : 原文 | 著录 | 图版 | 推断
origin         : manual | import | auto_fetch | algorithm | llm
```

> `origin` 只有后端写，前端只读，用来在界面上区分"人工录入 / 抓取 / 算法建议"。

### 1.4.1 注意：`status` 这个词在这个项目里有**三套不同取值**

同一个字段名，三张表三种含义。前端套颜色之前**先看它在哪个对象里**，别拿节点三态去套纠错记录。

| 出现在哪里 | 取值 | 含义 |
|---|---|---|
| `nodes[].status`、`edges[].status` | `已核对` / `待核对` / `存疑` | **数据可信度**。图上的实线/虚线/点线由它决定 |
| `corrections[].status` | `待处理` / `已采纳` / `已驳回` | **纠错工单的审核进度**。跟图上的线型无关 |
| `fetch_candidates[].status` | `待校核` / `已入库` / `已丢弃` | **抓取候选的处置结果** |

> 这是已知的设计瑕疵（同名不同义），之所以不改：改名要动 4 份文档和全部示例，收益不抵风险。**代价是每个读代码的人必须看这张表。**

### 1.4.2 两条全局裁决（已经吵过一轮，别再改）

**① `待核对` 和"桥边"不能都用虚线。**

`status` 已经有三种线型（solid / dashed / dotted），而图算法算出的"桥边"（`bridges`，一删就断的边）如果也用虚线，用户会误以为"桥边 = 没核对"。

**裁决**：`status` **独占线型**；桥边改用「**加粗 + `--color-warn` 警示色 + 两端箭头**」，**不许用虚线**。

| 视觉通道 | 谁用 | 取值 |
|---|---|---|
| 线型（type） | `status` | 已核对 solid / 待核对 dashed / 存疑 dotted |
| 线宽（width） | `confidence` | `1 + confidence * 3` |
| 颜色 + 箭头 | 桥边（`bridges`） | `--color-warn`，宽 +1.5，两端 `symbol: ['none','arrow']` |

两个信号走两个通道，互不干扰。**答辩时这是加分点**：说明我们想过"视觉编码会互相稀释"这件事。

**② 地点节点连不上边，不许硬凑关系。**

六种 `relation` 里**没有**"位于 / 发生于 / 葬于"，所以单独的地点节点（如"绍兴兰亭""昭陵"）能连的边很有限。

**裁决**：
- 地点只能通过 `记载`（文献 → 地点）或确实存在的史实关系连边；
- 连不上就**保留为孤立节点**，`/api/analyze` 的 `isolated` 会列出来，前端灰显并标"未关联"；
- **严禁**为了图好看造一条"位于"边，或把地点塞进别的字段假装连上了；
- 数据组负责后续补证，补不上就一直孤着——**孤着比编一条强**。

> 这条规则是本组对"数据真实性"最较真的地方：宁可图上有个孤零零的点，也不要一条编出来的线。


### 1.5 id 规则

| 对象 | 格式 | 例子 | 谁来生成 |
|---|---|---|---|
| 节点 | `n` + 4 位数字 | `n0001` | **后端**（前端不传，传了就必须唯一） |
| 边 | `e` + 4 位数字 | `e0001` | **后端** |
| 证据 | 自增整数 | `1` | 后端 |
| 主题 | 自增整数 | `1` | 后端 |

前端新建节点后，**必须用后端返回的 id**（`data.id`），不能自己拼。否则下一步加边一定找不到节点。

### 1.6 跨域

后端已开 `flask-cors`，前端本地用 `file://` 打开或 `localhost:5500` 都能调通。若浏览器报 CORS 错，先看后端是否在 5000 端口活着（`/api/health`），再检查是不是写成了 `https://`。

---

## 2. 接口总表（16 个，一页看完）

| # | 方法 | 路径 | 一句话用途 | 优先级 |
|---|---|---|---|---|
| 1 | GET | `/api/topics` | 主题下拉框的数据 | P0 |
| 2 | GET | `/api/graph?topic=` | 画关系图的主数据 | P0 |
| 3 | GET | `/api/evidence/<edge_id>` | 点连线后看依据 | P0 |
| 4 | POST | `/api/corrections` | 提交人工纠错 | P0 |
| 5 | GET | `/api/corrections` | 纠错记录列表 | P0 |
| 6 | POST | `/api/nodes` | 手动添加节点 | P0 |
| 7 | POST | `/api/edges` | 手动添加边（可带依据） | P0 |
| 8 | POST | `/api/import` | 导入 data.json | P0 |
| 9 | POST | `/api/auto_fetch` | 触发自动抓取 | P0 |
| 10 | GET | `/api/analyze?topic=` | 节点权重 / 社区 / 关联链 / 桥边 | P1 |
| 11 | GET | `/api/candidates?topic=` | 算法推荐的候选关系与证据 | P1 |
| 12 | GET | `/api/stats` | 数据规模与核对率（PPT 直接用） | P1 |
| 13 | GET | `/api/fetch_candidates` | 抓取候选池（待校核） | P2 |
| 14 | POST | `/api/fetch_candidates/<id>/review` | 采纳 / 丢弃一条抓取候选 | P2 |
| 15 | POST | `/api/corrections/<id>/review` | 审核一条纠错 | P2 |
| 16 | GET | `/api/health` | 服务是否活着 | P3 |

---

## 3. 逐个接口

### 3.1 `GET /api/topics` — 主题列表

**前端问**：有哪些主题可以查？
**后端答**：主题清单 + 每个主题有多少数据。

请求：无参数。

```json
{"code":0,"message":"ok","data":{
  "topics":[
    {"id":1,"name":"兰亭","aliases":["兰亭序","兰亭集序"],
     "summary":"永和九年兰亭雅集及其后世书法谱系",
     "status":"已核对","node_count":42,"edge_count":61,"verified_ratio":0.63}
  ]}}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | int | 主题 id |
| `name` | string | 主题名，唯一 |
| `aliases` | string[] | 别名，前端点击也能查 |
| `summary` | string | 一句话说明，可空 |
| `node_count` / `edge_count` | int | 该主题下节点 / 边数量 |
| `verified_ratio` | float | 已核对占比 0~1，保留两位小数 |

前端注意：空库返回 `topics: []`，**不是错误**，要显示"暂无主题"而不是报错。

---

### 3.2 `GET /api/graph?topic=兰亭` — 关系图主数据

**前端问**：主题"兰亭"的关系图长什么样？
**后端答**：全部节点 + 全部边 + 统计。

| 参数 | 必填 | 说明 |
|---|---|---|
| `topic` | 是 | 主题名或别名；找不到会再模糊匹配一次 |
| `types` | 否 | 逗号分隔，如 `人物,书法作品` |
| `relations` | 否 | 逗号分隔，如 `临摹,收藏` |
| `status` | 否 | `已核对` / `待核对` / `存疑` |
| `analyze` | 否 | 默认 `1`；传 `0` 时不算节点权重/社区（首次加载更快） |

```json
{"code":0,"message":"ok","data":{
  "topic":{"id":1,"name":"兰亭","summary":"..."},
  "nodes":[
    {"id":"n0001","name":"兰亭集序","type":"书法作品","dynasty":"东晋",
     "status":"已核对","source_url":"https://...","source_title":"《晋书·王羲之传》",
     "weight":0.82,"community":0,"evidence_count":3}
  ],
  "edges":[
    {"id":"e0001","source":"n0001","target":"n0002","relation":"临摹",
     "evidence":"冯承素摹本，世称神龙本","source_url":"https://...",
     "status":"已核对","confidence":0.9,"origin":"manual","evidence_count":2}
  ],
  "stats":{"node_count":42,"edge_count":61,"verified_ratio":0.63,
           "type_count":{"人物":12,"书法作品":9,"临本":8,"文献":7,"地点":3,"事件":3},
           "relation_count":{"临摹":18,"创作":11,"记载":10,"题跋":9,"收藏":7,"交游":6}}}}
```

| 节点字段 | 说明 | ECharts 怎么用 |
|---|---|---|
| `id` | 唯一 id | `data.id`，也是连线的 `source`/`target` |
| `name` | 显示名 | `data.name` |
| `type` | 六类之一 | 决定颜色（`categories` 或自定义 `itemStyle`） |
| `dynasty` | 朝代，可空 | tooltip 里显示 |
| `status` | 三态之一 | 已核对=实线描边，存疑=虚线/半透明 |
| `source_url` / `source_title` | 数据出处 | 面板里给"查看来源"链接 |
| `weight` | 0~1 节点权重 | `symbolSize = 20 + weight * 40` |
| `community` | 社区编号（整数） | 需要"按社区分色"时用它 |
| `evidence_count` | 关联证据条数 | 面板里显示"共 N 条依据" |

| 边字段 | 说明 | ECharts 怎么用 |
|---|---|---|
| `id` | 边 id | `links.id`，点击连线取它 |
| `source` / `target` | 两端节点 id | `links.source` / `links.target`（**名字正好对上，不用转换**） |
| `relation` | 六类之一 | `label.formatter` 显示在连线上 |
| `evidence` | 一句话证据摘要 | 面板标题下显示 |
| `status` | 三态 | `lineStyle.type`：已核对 `solid`，待核对 `dashed`，存疑 `dotted` |
| `confidence` | 0~1 | `lineStyle.width = 1 + confidence * 3` |
| `origin` | 来源类型 | 图例里区分"算法建议"的边 |

**三个必须注意的行为**

1. **筛了节点，被筛掉的边也会一起没。** 后端保证不返回悬空边，前端不用自己删。
2. **主题不存在** → `code:1`、`error_type:NOT_FOUND`、`message:"主题「XX」暂无数据"`。前端显示空态，并给三个推荐主题按钮。
3. **`analyze=0` 时 `weight`/`community` 字段直接不出现**，前端要判 `undefined`，别写死。

---

### 3.3 `GET /api/evidence/<edge_id>` — 这条线凭什么连着

**前端问**：e0001 这条线，依据在哪？
**后端答**：这条边本身 + 所有证据（可多条）+ 关联链。

请求示例：`GET /api/evidence/e0001`

```json
{"code":0,"message":"ok","data":{
  "edge":{"id":"e0001","source":"n0001","target":"n0002","relation":"临摹",
          "evidence":"冯承素摹本，世称神龙本","status":"已核对","confidence":0.9},
  "evidence":[
    {"id":1,"quote":"冯承素摹《兰亭集序》，钤神龙半印，世称神龙本。",
     "source_title":"《石渠宝笈》","source_url":"https://...","locator":"卷三",
     "quote_type":"著录","similarity":null,"verified":1},
    {"id":2,"quote":"……","source_title":"故宫博物院数字文物库",
     "source_url":"https://...","locator":"图版 34","quote_type":"图版",
     "similarity":null,"verified":0}
  ],
  "chain":[{"edge_id":"e0001","relation":"临摹","from":"兰亭集序","to":"神龙本"}],
  "tag":"依据充分"
}}
```

| `evidence[]` 字段 | 说明 |
|---|---|
| `quote` | 原文片段，**必显示，不许截断成"……"** |
| `source_title` | 出处名称 |
| `source_url` | 出处链接，有就渲染成可点链接 |
| `locator` | 位置（卷/页/行/图版），可空 |
| `quote_type` | 原文 / 著录 / 图版 / **推断**；`推断` 必须显著标黄 |
| `similarity` | 算法匹配分 0~1；人工录入的为 `null` |
| `verified` | 1 = 人工核对过原文，打绿色勾 |

`tag` 三种值，前端按它给颜色：
- `依据充分`（≥2 条且至少 1 条已核）→ 绿
- `单一依据`（只有 1 条）→ 黄
- `暂无依据`（空数组）→ 灰，并显示"暂无依据"，**绝不许前端自己编一句话填上**

`chain` 是"这两个东西之间所有直接连线"，用于在面板里解释"为什么 A 和 B 相关"。

---

### 3.4 `POST /api/corrections` — 人工纠错

**前端问**：这条数据错了，我改了，记一下。
**后端答**：收下了，编号多少。

```json
{"target_type":"edge","target_id":"e0001","field":"relation",
 "old_value":"临摹","new_value":"收藏",
 "reason":"《宣和画谱》著录为内府收藏，非临摹","submitter":"张三"}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `target_type` | 是 | `edge` 或 `node` |
| `target_id` | 是 | 边 id 或节点 id |
| `field` | 是 | edge 可改：`relation/status/evidence/source_url`；node 可改：`name/type/dynasty/status/source_url/source_title` |
| `old_value` | 否 | 原值，便于审核对照 |
| `new_value` | 是 | 新值，枚举字段必须合法 |
| `reason` | 是 | **≥5 字**，写清依据。写"错了"会被拒 |
| `submitter` | 否 | 谁提的，默认 `anonymous` |

成功：`{"code":0,"message":"ok","data":{"id":7,"status":"待处理"}}`

前端注意：**提交不代表立刻改数据**，要等审核（3.15）通过。页面上要写"已提交，待审核"，别让用户以为改成功了。

---

### 3.5 `GET /api/corrections?status=待处理` — 纠错记录

```json
{"code":0,"data":{"corrections":[
  {"id":7,"target_type":"edge","target_id":"e0001","field":"relation",
   "old_value":"临摹","new_value":"收藏","reason":"...","submitter":"张三",
   "status":"待处理","reviewer":"","review_note":"","created_at":"2026-10-17 21:03:11"}
]}}
```
`status` 可选：`待处理` / `已采纳` / `已驳回`，不传则全部。

---

### 3.6 `POST /api/nodes` — 手动加节点

```json
{"topic":"兰亭","name":"定武本","type":"临本","dynasty":"北宋",
 "source_url":"https://...","source_title":"《兰亭考》","status":"待核对","note":""}
```
- 主题不存在会**自动建一个**（状态待核对），前端不用先建主题。
- `type` 必须六选一；`status` 三选一，默认 `待核对`。
- 成功：`{"code":0,"data":{"id":"n0043","status":"待核对"}}`
- 重复（同主题同名同类型）：`code:1`、`DUPLICATE`，`message` 里带已有 id。

---

### 3.7 `POST /api/edges` — 手动加边

```json
{"topic":"兰亭","source":"n0001","target":"n0002","relation":"临摹",
 "evidence":"冯承素摹本，世称神龙本","source_url":"https://...",
 "status":"待核对","confidence":0.7,
 "evidence_list":[
   {"quote":"冯承素摹《兰亭集序》……","source_title":"《石渠宝笈》",
    "source_url":"https://...","locator":"卷三","quote_type":"著录"}
 ]}
```
- `source`/`target` 必须是已存在的节点 id，且不能相等。
- `evidence_list` 可以省略；但要标 `status:"已核对"` 就**必须**有依据，否则 `EVIDENCE_REQUIRED`。
- 成功：`{"code":0,"data":{"id":"e0062","evidence_ids":[11,12]}}`

前端注意：加边是"两步并一步"的接口——一次请求同时写边和依据，**不要拆成两次请求**（中间断网会出现"边有了但依据丢了"）。

---

### 3.8 `POST /api/import` — 导入 data.json

`Content-Type: application/json`，body 就是 `data.json` 的完整内容。

- 加 `?dry_run=1` 只检查不写库（前端"导入预览"按钮用这个）。
- 服务器上还需要请求头 `X-Import-Token: <口令>`，否则 `PARAM_INVALID`（前端导入页要提供一个口令输入框）。

```json
{"code":0,"message":"导入完成","data":{
  "dry_run":false,
  "inserted":{"topics":1,"nodes":42,"edges":61,"evidence":88},
  "updated":{"nodes":3,"edges":2},
  "skipped":0,"errors":[]}}
```
失败时 `data.errors` 是逐条清单：
```json
{"code":1,"message":"导入校验未通过（3 条错误）","data":{
  "errors":[{"table":"edges","id":"e0007","reason":"source 不存在: n9999"}]}}
```
**一条错，整批都不落库。** 前端要把 `errors` 逐条列出来给数据组看。

---

### 3.9 `POST /api/auto_fetch` — 抓一点新数据

```json
{"topic":"兰亭","keyword":"兰亭集序","source":"wikisource","limit":5}
```
- `limit` 默认 5，上限 20。
- 抓回来的东西**不会直接进关系图**，而是进"待校核池"（3.13）。这是有意的：评审会问"AI 抓的东西你怎么保证没错"，答案是"人不点头就不入库"。
- 成功：`{"code":0,"data":{"fetched":6,"candidates":[{"id":31,"score":0.71,"title":"兰亭集序"}]}}`
- 网络失败：`code:1`、`FETCH_FAILED`，`message` 带一句原因。

---

### 3.10 `GET /api/analyze?topic=兰亭` — 图算法结果

| 参数 | 说明 |
|---|---|
| `topic` | 必填 |
| `metric` | `all`（默认）/ `centrality` / `community` / `path` / `bridges` |
| `from` `to` | `metric=path` 时必填（节点 id） |

```json
{"code":0,"data":{
  "centrality":[{"id":"n0001","name":"兰亭集序","degree":0.71,"betweenness":0.43,"weight":0.86}],
  "communities":[{"community_id":0,"label":"书法作品·东晋","node_ids":["n0001","n0002"]}],
  "bridges":[["e0003","e0011"]],
  "path":{"from":"n0002","to":"n0010","length":3,
          "hops":[{"edge_id":"e0001","relation":"临摹","from":"兰亭集序","to":"神龙本"}]},
  "isolated":["n0038"]}}
```

三个可视化用法（答辩要讲到）：
- `weight` → 节点大小：重要的东西画得大。
- `communities` → 按社区分组配色：一眼看出"哪些东西是一伙的"。
- `bridges` → 一删就断的边，**加粗 + `--color-warn` + 两端箭头**（**不是虚线**，见 §1.4.2）："这条依据最脆弱"，是最能体现批判性思维的一处设计。
- `path` → 面板里画"A 为什么能连到 B"的链条。
- `isolated` → 没有任何边的节点，灰显标"未关联"，**不许藏、不许前端硬连**（见 §1.4.2 ②）。

两点不连通：`path.length=0`、`hops=[]`，`code` 仍是 0（不是错误）。

---

### 3.11 `GET /api/candidates?topic=兰亭` — 算法推荐

```json
{"code":0,"data":{
  "missing_evidence":[
    {"edge_id":"e0009","relation":"题跋","score":0.44,
     "hit":{"quote":"……","source_title":"《兰亭考》","locator":"卷五"},
     "suggestion":"该边 0 条证据，此段最相关，建议人工核对后补为证据"}],
  "suggested_edges":[
    {"source":"n0012","target":"n0004","relation":"交游","score":0.38,
     "origin":"algorithm","quote":"……","reason":"同段落共现 + 关键词『同游』"}],
  "llm_suggestions":[
    {"source":"n0012","target":"n0004","relation":"交游","confidence":0.6,
     "quote":"……","reason":"AI 建议：……",
     "warning":"AI 建议，未经核实，采纳前必须查原文"}]}}
```

前端硬性要求：
1. 三块要**分开展示**，`llm_suggestions` 必须带醒目的"AI 建议·未核实"标签；
2. 每条建议后面只能有"采纳"（跳到新增边表单，预填内容）和"忽略"两个按钮，**不能有一键全采纳**；
3. 没有建议时显示"暂无可推荐内容"，这是正常状态。

---

### 3.12 `GET /api/stats` — 数据规模（PPT 与首页角标）

```json
{"code":0,"data":{
  "total":{"nodes":88,"edges":104,"records":192,"evidence":210,
           "verified":128,"verified_ratio":0.67},
  "by_topic":[{"topic_id":1,"topic_name":"兰亭","node_count":42,"edge_count":61,
               "verified_ratio":0.63,"evidence_count":96}],
  "by_source":{"zh.wikisource.org":120,"g2.ltfc.net":38,"digicol.dpm.org.cn":34},
  "by_status":{"已核对":128,"待核对":44,"存疑":20},
  "by_origin":{"manual":96,"import":52,"auto_fetch":28,"algorithm":12,"llm":4},
  "target":{"count_ok":true,"verified_ok":true,"note":"挑战层：记录数>100 且 已核对>60%"},
  "fetch":{"pending":7,"accepted":28,"rejected":11}}}
```

口径写死（三方不许各自算）：
- `records = nodes + edges`
- `verified_ratio = verified / max(1, records)`
- `count_ok = records > 100`
- `verified_ok = verified_ratio > 0.60`

前端用法：首页右上角放一个角标"已收录 192 条 · 已核对 67%"；PPT 那页直接截图。

---

### 3.13 `GET /api/fetch_candidates` — 抓取待校核池

参数：`status`（默认 `待校核`）、`topic`。

```json
{"code":0,"data":{"candidates":[
  {"id":31,"keyword":"兰亭集序","page_title":"兰亭集序","source_url":"https://...",
   "score":0.71,"hit_terms":"兰亭集序,王羲之","suggested_relation":"记载",
   "raw_preview":"{{header|title=兰亭集序}} 兰亭集序 王羲之 ……",
   "cleaned_preview":"兰亭集序 王羲之 永和九年，岁在癸丑……",
   "status":"待校核","created_at":"2026-10-17 21:03:11"}]}}
```

前端必须**左右并排显示 `raw_preview` 和 `cleaned_preview`**（清洗前后对比）。这一屏就是答辩时证明"清洗这一步真的做了"的证据。

---

### 3.14 `POST /api/fetch_candidates/<id>/review` — 采纳 / 丢弃

```json
{"action":"accept","node_id":"n0001","target_id":"n0005","relation":"记载",
 "reviewer":"王五","review_note":"原文确为《晋书》所载"}
```
- `accept` 会建一条边 + 一条证据，状态均为 `待核对`；`action` 也可传 `reject`。
- `reject` 时 `review_note` **必填**（写清为什么不要，这也是数据质量记录）。

---

### 3.15 `POST /api/corrections/<id>/review` — 审核纠错

```json
{"action":"adopt","reviewer":"李四","review_note":"已核原书"}
```
- `adopt`：真正改数据，并把那条记录的状态**降回 `待核对`**（改过就要重核）。
- `reject`：只改状态。
- 已处理过的再次审核 → `PARAM_INVALID`。

---

### 3.16 `GET /api/health` — 服务活着吗

```json
{"code":0,"data":{"db":"ok","counts":{"topics":1,"nodes":88,"edges":104},
 "llm":"off","version":"1.0.0","time":"2026-10-17 22:10:00"}}
```
前端启动时可以先打一次，失败就显示"服务未启动，请检查后端"。

---

## 4. 一次完整交互长什么样（时序）

```
用户输入"兰亭" → 点查询
  ① GET /api/graph?topic=兰亭          → 拿到 nodes/edges → 渲染力导向图
  ② 用户点节点 n0001                   → 用 ①里已有的字段直接渲染右侧面板（不发请求）
  ③ 用户点连线 e0001                   → GET /api/evidence/e0001 → 面板显示证据列表 + tag
  ④ 用户点"这条错了"                   → 弹纠错表单 → POST /api/corrections → 提示"待审核"
  ⑤ 用户点"手动添加"                   → POST /api/nodes（先）→ 用返回的 id → POST /api/edges
  ⑥ 用户点"抓取更多"                   → POST /api/auto_fetch → 提示"已抓 6 条，待校核"
  ⑦ 用户点"校核"                       → GET /api/fetch_candidates → 对比 raw/cleaned
                                        → POST /api/fetch_candidates/31/review accept
  ⑧ 页面刷新                           → 重复 ①，看到新边（状态：待核对，虚线）
```

**关键点**：②点节点不用发请求。`/api/graph` 已经把节点详情全给了，再发一次纯属给自己加 bug。

---

## 5. 联调顺序（别一上来就写界面）

| 步 | 做什么 | 谁先做 | 验收 |
|---|---|---|---|
| 1 | `curl /api/health` | 后端 | 返回 `code:0` |
| 2 | `curl /api/topics` | 后端 | 有主题 |
| 3 | `curl "/api/graph?topic=兰亭"` | 后端 | nodes/edges 非空 |
| 4 | 前端把 3 的 JSON 存成本地文件，直接渲染 | 前端 | **不等后端也能出图** |
| 5 | 前端接真接口 | 前端 | 图能出来 |
| 6 | 点连线 → evidence | 双方 | 面板出依据 |
| 7 | 纠错 / 添加 / 抓取 | 双方 | 数据真的进库 |

第 4 步是关键：前端先把 `graph.json` 放本地写死渲染，界面能跑起来再对接。这样前后端并行，谁也不等谁。

---

## 6. 怎么检查这份文档完不完整

照着打勾，全勾上才算合格（这一节给 Codex 操作员自查用）：

- [ ] 16 个接口，每个都有：路径、方法、请求参数表、成功示例、失败示例
- [ ] 每个字段都能在 `docs/backend.md` 第 13 章"数据契约摘要"里找到，没有凭空出现的字段
- [ ] 五个枚举各出现一次完整清单，且与 `backend.md` 第 3 章 CHECK 约束逐字一致
- [ ] `error_type` 九种，每种都写了"前端怎么办"
- [ ] id 规则写明"前端不许自己拼"
- [ ] 时序图覆盖：查询 → 点节点 → 点连线 → 纠错 → 添加 → 抓取 → 校核
- [ ] 写了"筛节点时边也跟着筛"这类容易踩的坑
- [ ] 写了空数据、网络失败、LLM 关闭三种降级表现
- [ ] 与 `backend.md` 第 14 章差异表逐条对照过，没有第二条说法

**更狠的一招**：把这份文档 + `backend.md` 一起丢给 AI，问一句"这两份文档有没有互相矛盾的地方"。答"没有"并且你说得出理由，才算真的一致。

---

## 7. 变更记录

| 版本 | 日期 | 改了什么 | 谁改的 |
|---|---|---|---|
| v1.0 | 2026-10-17 | 首版；在原 8 个接口基础上补 `analyze/candidates/stats/health/fetch_candidates/corrections review`，`edges.source` 保持原名，`nodes.source` 改名 `source_url` | Codex 操作员 |

> 改这份文档必须做三件事：改版本号、在下面记一行、通知前端 / 后端 / 数据三个人。少一件，第二天就会出"我这边传的是 source，他那边要 source_url"的事故。
