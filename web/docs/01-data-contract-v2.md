# 数据契约 v2

> 版本：v2.0（2026-10-19）
> 权威度：**最高**。字段名、枚举、ID、状态规则以此为准；旧 `data.md` 与本文件冲突时，以本文件为准。
> 数据文件：
> - legacy：`data/data-3topics.v2.json`（141 条 = 72 节点 + 69 边）
> - UI：`data/ui/entries.json`、`places.json`、`relations.json`、`topics.json`、`facets.json`
> - 生成脚本：`tools/build_ui_data.py`（只改脚本，不手改 UI JSON）

---

## 1. 两层数据，不要混

| 层 | 文件 | 谁用 | 说明 |
|---|---|---|---|
| **legacy 层** | `data/data-3topics.v2.json` | 后端导入、旧 16 接口、采集包 | `topics/nodes/edges`，4 位 ID，6 类节点、6 种关系 |
| **UI 层** | `data/ui/*.json` | 文脉山河前端 | `Entry/PlacePoint/RelationEdge`，5 类展示、`genre` 体裁、坐标、时间轴 |

> UI 层是 legacy 层的**投影**，不是第二份真相。改数据只改 legacy，然后跑 `python tools/build_ui_data.py`。

---

## 2. legacy 层结构

```json
{
  "topics": [{"name": "兰亭", "aliases": ["兰亭序"], "summary": "..."}],
  "nodes": [
    {"id": "n0002", "topic": "兰亭", "name": "兰亭集序", "type": "书法作品",
     "dynasty": "东晋", "source_url": "https://zh.wikisource.org/wiki/...",
     "source_title": "《兰亭集序》", "status": "待核对", "confidence": 0.6,
     "note": "行书；28 行 324 字；真迹不存"}
  ],
  "edges": [
    {"id": "e0003", "topic": "兰亭", "source": "n0002", "target": "n0003",
     "relation": "记载", "evidence": "序文自述雅集时间地点",
     "source_url": "https://...", "status": "待核对", "confidence": 0.6,
     "evidence_list": [{"quote": "永和九年……", "source_title": "《兰亭集序》",
       "source_url": "https://...", "locator": "首段", "quote_type": "原文"}]}
  ]
}
```

### 2.1 节点字段

| 字段 | 必填 | 规则 |
|---|---|---|
| `id` | 是 | `n` + 4 位数字；全局唯一；采集包可用 `n9xxx`，导入时重映射 |
| `topic` | 是 | 必须出现在 `topics[].name` |
| `name` | 是 | 简体优先；同主题 + 同名 + 同类型唯一 |
| `type` | 是 | 六选一：文献 / 书法作品 / 临本 / 人物 / 地点 / 事件 |
| `dynasty` | 否 | 东晋 / 唐 / 北宋 / 南宋 / 元 / 明 / 清 / 不详 |
| `source_url` | 强烈建议 | 深链接优先；只有库主页时最高只能“待核对” |
| `source_title` | 强烈建议 | 书名 + 卷次，如《晋书》卷八十·王羲之传 |
| `status` | 是 | 已核对 / 待核对 / 存疑 |
| `confidence` | 否 | 0–1；导入时保留；不参与“已核对”判定 |
| `note` | 否 | 争议点、字数、别名说明；UI 会显示为摘要 |

### 2.2 边字段

| 字段 | 必填 | 规则 |
|---|---|---|
| `id` | 是 | `e` + 4 位；全局唯一；采集包可用 `e9xxx` |
| `topic` | 是 | 同节点 |
| `source` / `target` | 是 | **节点 id**，不是名字；不能相等 |
| `relation` | 是 | 六选一：创作 / 临摹 / 记载 / 交游 / 收藏 / 题跋 |
| `evidence` | 否 | 一句话摘要；真正依据在 `evidence_list` |
| `source_url` | 否 | 该关系的主要出处 |
| `status` | 是 | 三态；`已核对` 必须有至少 1 条 evidence |
| `confidence` | 否 | 0–1 |
| `origin` | 否 | manual / import / auto_fetch / algorithm / llm；导入默认 `import` |
| `evidence_list` | 否 | 见 2.3；`已核对` 时不能为空 |

### 2.3 evidence_list 元素

| 字段 | 必填 | 说明 |
|---|---|---|
| `quote` | 是 | 原文照抄；不许“……”占位；不许把推断写成原文 |
| `source_title` | 建议 | 书名/篇名/藏品库名 |
| `source_url` | 建议 | **深链接**，不能只写库主页 |
| `locator` | 建议 | 卷/页/行/图版/藏品号 |
| `quote_type` | 是 | 原文 / 著录 / 图版 / 推断 |
| `verified` | 否 | 0/1；人工核过原文才 1。后端可在边标“已核对”时置 1 |

---

## 3. 状态规则（硬约束）

| 对象 | 条件 | 结果 |
|---|---|---|
| 边 | 想标 `已核对`，但 evidence 数为 0 | 拒绝：`EVIDENCE_REQUIRED` |
| 边 | 抓取候选 accept | 建边 + evidence，状态 `待核对`，`origin=auto_fetch` |
| 边 | 采纳纠错 | 目标字段更新，状态强制降 `待核对` |
| 节点 | 想标 `已核对` | 必须 `source_url` 是深链接 + `source_title` 非空 + 3 分钟能找到原句/原条目 |
| 节点 | 只有库主页/检索页 | 最高 `待核对`；查不到/有争议 → `存疑` |
| 任何 | 机器置信度高 | 仍是 `待核对`；只有人点“通过”并签字才 `已核对` |

> **60% 口径**：`records = nodes + edges`，`verified = 已核对节点 + 已核对边`，`verified_ratio = verified / max(1, records)`。141 条的 60% = 85 条。当前 0 条；先核演示路径。

---

## 4. 类型映射：6 类 legacy → 5 类 UI

| legacy `type` | UI `type` | UI `subtype` | 说明 |
|---|---|---|---|
| 人物 | 人物 | 人物 | 红 |
| 地点 | 地点 | 地点 | 绿；有 `lon/lat` 才上地图 |
| 文献 | 作品 | 文献 | 赭石 |
| 书法作品 | 作品 | 书法作品 | 赭石 |
| 临本 | 作品 | 临本 | 赭石 |
| 事件 | 事件 | 事件 | 黛蓝（第 5 类，为不丢数据而加） |
| — | 体裁 | — | 不是节点；由 `genre` 字段做筛选 |

> 文脉山河原稿是 4 类；v2 增加“事件”第 5 类，原因是旧数据有 5 个事件节点，不想丢。视觉上仍是四色为主，事件用黛蓝、小一号。若坚持 4 类，事件只进时间轴、不进关系图，需在 `05-前端` 里注明。

---

## 5. UI 层结构

### 5.1 Entry

```json
{
  "id": "n0002",
  "name": "兰亭集序",
  "type": "作品",
  "subtype": "书法作品",
  "topic": "兰亭",
  "dynasty": "东晋",
  "years": "",
  "aliases": ["兰亭序", "禊帖"],
  "summary": "行书；28 行 324 字；真迹不存",
  "tags": ["书法作品", "东晋", "兰亭"],
  "genre": "序",
  "timeline": [{"year": "永和九年（353）", "text": "记载 · 兰亭雅集", "place": "兰亭"}],
  "works": [{"title": "兰亭集序", "line": "", "relation": "本条目"}],
  "places": [{"name": "绍兴兰亭", "lon": 120.49, "lat": 29.93, "modern": "浙江绍兴"}],
  "relations": [{"id": "e0003", "name": "兰亭雅集", "type": "事件", "label": "记载", "direction": "out"}],
  "sources": [{"label": "《兰亭集序》", "url": "https://..."}],
  "confidence": 0.6,
  "status": "待核对",
  "media": [],
  "legacy": {"id": "n0002", "type": "书法作品", "topic": "兰亭"}
}
```

### 5.2 PlacePoint

```json
{"id": "n0028", "name": "绍兴兰亭", "modern": "浙江绍兴",
 "lon": 120.49, "lat": 29.93, "dynasty": "不详",
 "count": 1, "topic_count": 28, "figures": ["王羲之", "唐太宗"],
 "topic": "兰亭", "summary": "今绍兴兰亭；..."}
```

### 5.3 RelationEdge

```json
{"id": "e0003", "topic": "兰亭", "source": "n0002", "target": "n0003",
 "source_name": "兰亭集序", "target_name": "兰亭雅集",
 "relation": "记载", "label": "记载", "confidence": 0.6,
 "status": "待核对", "evidence": "序文自述..."}
```

---

## 6. 采集包（crawler → 网站）

`crawler/` 导出的 zip：

```
manifest.json     版本、数量、data_sha256、generated_at
data.json         legacy 结构（nodes/edges/evidence_list/media），可用 n9xxx/e9xxx
review.json       每条候选的复核记录
media/            图片文件
README.txt        导入说明
```

### 6.1 导入重映射

- 采集包的 `n9xxx` / `e9xxx` 是**临时 ID**。后端导入时：
  1. 为每个节点分配下一个空闲 4 位 `n####`，记录 `old_id -> new_id`；
  2. 边的 `source/target` 按映射替换；
  3. 冲突的 `(source,target,relation)` 跳过并计入 `skipped`；
  4. 全部在一个事务里；一条错整批回滚。
- 导入后节点默认 `待核对`；`review.json` 里人工 `approved` 的候选才可置 `已核对`，并写 `reviewer/reviewed_at`。
- 图片：复制到后端 `media/`，`media.json` 的 `node_id` 按映射替换；`license/credit` 必填，默认“待确认”不允许对外发布。

### 6.2 导入端点

```
POST /api/import/package
Content-Type: application/zip
X-Import-Token: <口令>
```

详见 `02-接口契约-v2.md`。

---

## 7. 当前数据现状（必须如实写进 PPT）

| 指标 | 数值 |
|---|---|
| 主题 | 3：兰亭 28 / 黄州 21 / 庐山 23（节点） |
| 记录 | **141**（72 节点 + 69 边） |
| 已核对 | **0** |
| 有引文的边 | 17 / 69（24.6%） |
| 有深链接的节点 / 边 | 20 / 72、19 / 69（按 `/wiki/` 粗算；搜韵/馆藏深链接另计） |
| 存疑 | 29 / 141（20.6%） |
| 六类节点 | 人物 27、文献 19、地点 10、书法作品 6、临本 5、事件 5 |
| 地图点 | 10（黄州 4、庐山 4、绍兴兰亭、昭陵） |
| 桥边 | 兰亭 21/27、黄州 13/22、庐山 16/19（近似树状） |

> **不要**把 `confidence` 高当成“已核对”。`0.9` 只说明来源/引文看起来完整，没有人工签字就还是 `待核对`。

---

## 8. 三条红线

1. **不编来源**：URL、页码、书名对不上，立刻降 `存疑` 或删除。
2. **不把推断写成原文**：推断放 `quote_type=推断`，并在 `note` 写清。
3. **不删存疑记录**：存疑只能降级/补证，不许为了比例物理删除。

---

## 9. 版本与变更

| 版本 | 日期 | 改了什么 |
|---|---|---|
| v2.0 | 2026-10-19 | 141 条；6→5 类映射；新增 `genre`/`lon`/`lat`/`media`；新增采集包与导入重映射；状态规则写死 |

改本文件必须同时改：`tools/build_ui_data.py`、`02-接口契约-v2.md`、`04-后端与导入.md`、`05-前端-文脉山河.md`。
