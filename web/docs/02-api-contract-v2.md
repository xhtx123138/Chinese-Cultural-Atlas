# 接口契约 v2

> 版本：v2.0（2026-10-19）
> 权威度：**接口最高**。旧 `INTERFACE_CONTRACT.md` 的 16 个接口继续有效（legacy 层）；本文件新增 UI 层与导入端点。
> 前端：`frontend/`（文脉山河）；后端：`backend/`；采集：`crawler/`。

---

## 0. 总原则

1. **统一信封**：所有接口返回 `{code, message, data}`；`code=0` 成功，`code=1` 失败；业务错误一律 HTTP 200。
2. **名字不许改**：字段名、路径、枚举以此文件 + `01-数据契约-v2.md` 为准。
3. **两层接口**：
   - legacy 层：`/api/topics`、`/api/graph`、`/api/evidence/...` 等 16 个，保持旧前端/工具/测试可用；
   - UI 层：`/api/ui/...`，只给文脉山河用，返回 `Entry/PlacePoint` 结构。
4. **前端只写相对路径**：`/api/...`，不写 `127.0.0.1:5000`；开发时用 Vite proxy 或 `VITE_API_BASE`。
5. **静态兜底**：前端默认读 `src/data/*.json`；配置 `VITE_API_BASE` 后才走接口。

---

## 1. 错误类型（9 种，沿用 legacy）

| `error_type` | 什么时候出现 | 前端怎么办 |
|---|---|---|
| `PARAM_MISSING` | 必填参数没传 | 高亮 `field` |
| `PARAM_INVALID` | 枚举/类型/理由长度不对 | 提示合法值 |
| `NOT_FOUND` | 主题/节点/边/词条不存在 | 空态 |
| `DUPLICATE` | id / 同一条边重复 | 显示已有 id |
| `EVIDENCE_REQUIRED` | 想标“已核对”但没依据 | 提示补依据 |
| `DB_ERROR` | 数据库异常 | 通用“服务异常” |
| `FETCH_FAILED` | 抓取失败/超时/403 | 提示稍后重试或手动加 |
| `LLM_UNAVAILABLE` | LLM 关闭/失败 | 静默降级 |
| `INTERNAL` | 未捕获异常 | 通用“服务异常” |

失败示例：

```json
{"code":1,"message":"缺少参数 topic","data":{"error_type":"PARAM_MISSING","field":"topic"}}
```

---

## 2. legacy 层：原 16 个接口（保留）

> 详细请求/响应见旧 `INTERFACE_CONTRACT.md`；v2 只做两处调整：
> ① `verified` 在边标“已核对”时置 1；② `/api/edges` 增加可选 `origin`。

| # | 方法 | 路径 | 用途 | v2 状态 |
|---|---|---|---|---|
| 1 | GET | `/api/topics` | 主题列表 | 保留 |
| 2 | GET | `/api/graph?topic=` | 关系图主数据 | 保留 |
| 3 | GET | `/api/evidence/<edge_id>` | 连线依据 | 保留 |
| 4 | POST | `/api/corrections` | 提交纠错 | 保留 |
| 5 | GET | `/api/corrections?status=` | 纠错列表 | 保留 |
| 6 | POST | `/api/nodes` | 手动加节点 | 保留 |
| 7 | POST | `/api/edges` | 手动加边（可带依据/`origin`） | 保留 + 加 `origin` |
| 8 | POST | `/api/import` | 导入 legacy JSON | 保留 |
| 9 | POST | `/api/auto_fetch` | 抓取到候选池 | 保留（默认 `limit=5`） |
| 10 | GET | `/api/analyze?topic=` | 中心度/社区/桥边/关联链 | 保留 |
| 11 | GET | `/api/candidates?topic=` | 算法/LLM 建议 | 保留（`use_llm` 默认 0） |
| 12 | GET | `/api/stats` | 规模/核对率 | 保留 |
| 13 | GET | `/api/fetch_candidates` | 抓取候选池 | 保留 |
| 14 | POST | `/api/fetch_candidates/<id>/review` | 采纳/丢弃 | 保留 |
| 15 | POST | `/api/corrections/<id>/review` | 审核纠错 | 保留 |
| 16 | GET | `/api/health` | 健康检查 | 保留 |

### 2.1 对 legacy 的两个小修改

**① `/api/edges` 增加 `origin`（可选）**

```json
{"topic":"兰亭","source":"n0001","target":"n0002","relation":"临摹",
 "status":"待核对","confidence":0.7,"origin":"algorithm",
 "evidence_list":[{"quote":"……","source_title":"《石渠宝笈》","quote_type":"著录"}]}
```

- `origin` 只允许 `manual/import/auto_fetch/algorithm/llm`；不传默认 `manual`。
- 前端“采纳 AI 建议”时传 `origin:"llm"`；“采纳算法建议”传 `algorithm`。

**② “已核对”时 `verified` 置 1**

- 任何路径把边标 `已核对`（import/手动/审核采纳/patch），后端在同一事务里把该边所有 evidence 的 `verified` 置 1。
- 这样 `/api/evidence` 的 `tag` 才可能返回“依据充分”（≥2 条且 ≥1 条 `verified=1`）。

---

## 3. UI 层：给文脉山河的 7 个接口

> 前缀统一 `/api/ui/`。所有 `data` 内是“文脉山河数据”，不要和 legacy 的 `nodes/edges` 混。

### 3.1 `GET /api/ui/facets`

一次返回筛选项与主题卡。

```json
{"code":0,"message":"ok","data":{
  "types":["人物","地点","作品","事件"],
  "dynasties":["东晋","唐","北宋","南宋","元","明","清","魏晋","不详"],
  "genres":["序","诗","词","赋","记","帖","跋","图","志","考"],
  "topics":[{"name":"兰亭","aliases":["兰亭序"],"summary":"...","node_count":28,"edge_count":28,
             "lon":120.49,"lat":29.93,"modern":"浙江绍兴"}]
}}
```

### 3.2 `GET /api/ui/search`

| 参数 | 必填 | 说明 |
|---|---|---|
| `q` | 否 | 检索词；空=全部 |
| `fuzzy` | 否 | `1` 时匹配别名/摘要/标签；默认 0（只匹配名称/别名/朝代/类型） |
| `relation` | 否 | `1` 时沿关系边扩展一跳，结果带 `relatedFrom` |
| `block` | 否 | 逗号分隔朝代，如 `宋,明` |
| `focus` | 否 | `人物/地点/作品/事件/体裁`；`体裁` 用 `genre` |
| `page` / `size` | 否 | 默认 1 / 30，上限 100 |

响应 `data`：

```json
{
  "total": 28,
  "items": [ { "id": "n0002", "name": "兰亭集序", "type": "作品", "...": "同 Entry" } ],
  "places": [ { "id": "n0028", "name": "绍兴兰亭", "lon": 120.49, "lat": 29.93, "count": 1, "topic_count": 28 } ],
  "tookMs": 12,
  "relatedFrom": {"n0001": "兰亭集序"}
}
```

规则：
- 先按 `focus` 限定类型（`体裁` 看 `genre` 非空），再按 `block` 排除朝代，最后按 `fuzzy` / `relation` 扩展；
- `relation=1` 时，只有“种子结果”的一跳邻居，不递归；
- 结果按 `关系数 desc, confidence desc, name` 排序；
- 空结果 `total=0, items=[]`，`code` 仍为 0。

### 3.3 `GET /api/ui/entries/<id>`

```json
{"code":0,"message":"ok","data": { "id":"n0002", "name":"兰亭集序", "type":"作品", "...": "同 Entry" }}
```

- 不存在 → `NOT_FOUND`。
- `Entry` 字段见 `01-数据契约-v2.md` 第 5.1 节。

### 3.4 `GET /api/ui/map/points`

| 参数 | 说明 |
|---|---|
| `q` / `block` / `focus` | 同 search，用于只显示命中地点 |

```json
{"code":0,"data":{"points":[
  {"id":"n0028","name":"绍兴兰亭","modern":"浙江绍兴","lon":120.49,"lat":29.93,
   "dynasty":"不详","count":1,"topic_count":28,"figures":["王羲之","唐太宗"],
   "topic":"兰亭","summary":"..."}
]}}
```

- 没有 `lon/lat` 的地点不返回（但要保留在条目里）。
- `count` = 该地点直接关系数；`topic_count` = 同主题词条数；前端可用于点大小/悬浮。

### 3.5 `GET /api/ui/graph/<id>?mode=ego|full`

```json
{"code":0,"data":{
  "center":"n0002",
  "mode":"ego",
  "nodes":[{"id":"n0002","name":"兰亭集序","type":"作品"},
           {"id":"n0001","name":"王羲之","type":"人物"}],
  "edges":[{"id":"e0001","source":"n0001","target":"n0002","label":"创作"}]
}}
```

- `ego`：中心 + 最多 8 个一跳邻居；
- `full`：同主题最多 20 个节点 + 它们之间的边；
- 节点颜色由 `type` 决定；边标签用 `label`。

### 3.6 `GET /api/ui/places/<id>/entries`

```json
{"code":0,"data":{"items":[{"id":"n0002","name":"兰亭集序","type":"作品"}]}}
```

- 地点不存在 → `NOT_FOUND`；没有关联 → `items: []`。

### 3.7 `GET /api/ui/topics`

```json
{"code":0,"data":{"topics":[
  {"name":"兰亭","aliases":["兰亭序"],"summary":"...","node_count":28,"edge_count":28,
   "lon":120.49,"lat":29.93,"modern":"浙江绍兴"}
]}}
```

---

## 4. 采集包导入：`POST /api/import/package`

**请求**

```
POST /api/import/package
Content-Type: application/zip
X-Import-Token: <IMPORT_TOKEN>
Body: zip 二进制（≤ 20MB）
```

zip 结构见 `01-数据契约-v2.md` 第 6 节。

**成功**

```json
{"code":0,"message":"导入完成","data":{
  "inserted":{"topics":1,"nodes":2,"edges":1,"evidence":3,"media":1},
  "updated":{"nodes":0,"edges":0},
  "skipped":0,
  "errors":[],
  "remap":{"n9001":"n0030","n9002":"n0031","e9001":"e0029"}
}}
```

**失败**

```json
{"code":1,"message":"导入校验未通过（1 条错误）","data":{
  "errors":[{"table":"edges","id":"e9001","reason":"source 不存在: n9999"}]
}}
```

规则：
- 校验 `manifest.format/version`、`data.json` 的字段/枚举/悬空边/自环/重复边；
- `n9xxx/e9xxx` 临时 ID 按“下一个空闲 4 位”重映射；边同步；
- 默认 `status=待核对`；只有 `review.json` 里 `approved` 的候选可 `已核对`；
- 图片复制到 `backend/media/`，`license/credit` 缺失时标“待确认”，不允许直接公开发布；
- 一条错整批回滚（事务）。

**token 缺失/错误** → `PARAM_INVALID`，`message` 说明“X-Import-Token 缺失或错误”。

---

## 5. 前端如何使用

| 模式 | 配置 | 数据来源 |
|---|---|---|
| 静态（默认） | 无 | `frontend/src/data/*.json` |
| 接后端 | `VITE_API_BASE=http://127.0.0.1:5000/api` | `/api/ui/*` |

前端封装：

```ts
const BASE = import.meta.env.VITE_API_BASE || "";
async function api<T>(path: string): Promise<T> {
  const res = await fetch(BASE + path);
  const json = await res.json();
  if (!res.ok || json.code !== 0) throw new Error(json.message || "请求失败");
  return json.data as T;
}
```

- 先加载 `/api/ui/facets`；失败则回退到静态 JSON；
- 搜索/地图/词条/图谱都走 `/api/ui/*`；
- 纠错表单：`POST /api/corrections`（legacy），返回“待审核”。

---

## 5.1 校对状态（网页 `/curate` 用）

```http
POST /api/ui/entries/<id>/status
POST /api/ui/relations/<id>/status
X-Review-Token: <REVIEW_TOKEN>
Content-Type: application/json

{"status":"已核对|待核对|存疑","reviewer":"真名","note":"依据"}
```

- `X-Review-Token` 必须等于服务器 `REVIEW_TOKEN`（默认同 `IMPORT_TOKEN`）；
- 只改展示/统计状态，不改来源；写 `data/ui/*.json` 与 `data/reviews.json` 审计；
- 成功 `data` 返回更新后的对象。

## 5.2 地名 → 经纬度

```http
GET /api/geo/geocode?name=苏州
```

- 先查 `data/geo/gazetteer.json` 本地库；查不到返回 `found:false`，不硬造坐标；
- `GEOCODER=nominatim` 时才联网查未知地名，结果写 `data/geo/cache.json`，需人工复核；
- 导入采集包时，新主题/地点节点会自动走这个查询，补地图点。

## 5.3 主题 / 批量校对

```http
POST /api/ui/topics
POST /api/ui/entries/<id>/topic
POST /api/ui/batch_status
X-Review-Token: <REVIEW_TOKEN>
Content-Type: application/json
```

- `topics`：`{name, aliases, summary, lon, lat, modern}`，前端可新增/修改主题；有坐标会自动建地图点；
- `entries/<id>/topic`：`{topic}`，把词条改到新主题；
- `batch_status`：`{kind:"entries|relations", ids:[...], status, reviewer, note}`，一次改多条；
- 成功后写 `data/ui/*.json` 与 `data/reviews.json`。

---

## 6. 验收命令（最小集）

```bash
BASE=http://127.0.0.1:5000

curl -s $BASE/api/health
curl -s $BASE/api/ui/facets
curl -s "$BASE/api/ui/search?q=兰亭"
curl -s "$BASE/api/ui/entries/n0002"
curl -s "$BASE/api/ui/map/points"
curl -s "$BASE/api/ui/graph/n0002?mode=ego"
curl -s "$BASE/api/ui/places/n0028/entries"

# 导入包（先由采集台导出 zip）
curl -s -X POST $BASE/api/import/package \
  -H "Content-Type: application/zip" \
  -H "X-Import-Token: $IMPORT_TOKEN" \
  --data-binary @package.zip
```

判定：`code=0`；`/api/ui/search?q=兰亭` 至少 26 条；`/api/ui/entries/n0002` 有 `relations/places/sources`；导入后 `nodes/edges` 计数增加。

---

## 7. 版本

| 版本 | 日期 | 变更 |
|---|---|---|
| v2.0 | 2026-10-19 | 新增 `/api/ui/*` 7 个接口；新增 `POST /api/import/package`；legacy 16 保留；`origin` 可写；`verified` 自动置 1 |

改本文件必须同步：`01-数据契约-v2.md`、`04-后端与导入.md`、`05-前端-文脉山河.md`、`AGENTS.md`。
