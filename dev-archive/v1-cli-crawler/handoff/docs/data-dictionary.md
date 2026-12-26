# 数据字典

## 1. 节点（node）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | `n` + 4–5 位数字，全局唯一 |
| `topic` | string | 主题名，必须在 `topics[].name` 里 |
| `name` | string | 名称，简体 |
| `type` | enum | `文献` / `书法作品` / `临本` / `人物` / `地点` / `事件` |
| `dynasty` | string | 朝代，可写「不详」 |
| `source_url` | string | 出处链接；**允许为空**（表示查不到，标 `no_source`） |
| `source_title` | string | 出处名称，如「《岳阳楼记》」 |
| `status` | enum | `已核对` / `待核对` / `存疑` |
| `confidence` | number | 0–1 |
| `note` | string | 备注；「待核/传称/异说」这类推断写在这里 |

## 2. 边（edge）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | `e` + 4–5 位数字 |
| `topic` | string | 同节点 |
| `source` / `target` | string | **节点 id**，不是名字 |
| `relation` | enum | `创作` / `临摹` / `记载` / `交游` / `收藏` / `题跋` |
| `evidence` | string | 一句话依据（人话） |
| `source_url` | string | 出处链接 |
| `status` | enum | 同上 |
| `confidence` | number | 0–1 |
| `evidence_list` | array | 引文，见下 |

### evidence_list 元素

| 字段 | 说明 |
|---|---|
| `quote` | **原文照抄，一字不改**（子串必须能在 `source_url` 页面里找到） |
| `source_title` | 书名/篇名 |
| `source_url` | 具体页面链接（**不能只写库主页**） |
| `locator` | 卷/页/行/图版 |
| `quote_type` | `原文` / `著录` / `图版` / `推断` |

## 3. 导入校验（import_data.py 必须做）

1. `id` 匹配 `^[ne]\d{4,5}$` 且不重复
2. 枚举值合法
3. `edge.source` / `edge.target` 必须存在于 `nodes`
4. `source != target`
5. 同一 `(source,target,relation)` 不重复
6. `status='已核对'` 的边必须有 `evidence_list` 或 `evidence`
7. `confidence` 在 0–1

**任一不过 → 整批回滚。**

## 4. 置信度口径（已冻结）

`confidence = S × E × I`，四舍五入到 0.05，上限 0.95。

| 因子 | 取值 |
|---|---|
| S 来源 | 条目页 1.0 / 库主页 0.8 / 无 URL 0.4 |
| E 证据 | 已回查 1.0 / 仅摘要 0.6 / 无 0.4 |
| I 推断 | 无推断 1.0 / 含「待核」 0.85 / 存疑 0.70 |

阈值：节点 0.70 免审、关系边 0.85 免审、坐标 0.95 免审；低于 0.50 进候选池；低于 0.35 删除。

## 5. review.json（审核结果）

```json
{"e1101": {"state":"已核对","reviewer":"张三","at":"2026-10-20 15:12","note":"核对无误"}}
```

`state` 只能是三态。**导入时套用**，防止全量覆盖把已核对降级。

## 6. verify.json（引文回查）

```json
{"e1101": {"state":"exact","page_ok":true,"quote_used":"...","suggest":"原文","title":"岳陽樓記"}}
```

`state`：`exact` / `cleaned` / `fuzzy` / `failed` / `wrong_page` / `no_deep_link`。

## 7. review-queue.json（复核队列）

```json
{"counts":{"A":15,"B":52},"total":67,
 "items":[{"kind":"edge","id":"e1101","topic":"岳阳","level":"A",
           "reason":"weak_support","sentence":"…","from":"滕子京",
           "relation":"创作","to":"岳阳楼","source_url":"…","hint":"…"}]}
```

- `level=A`：必审（引文对不上/页面错/支撑弱/从没回查）
- `level=B`：待补（没引文、节点无来源）
- `reason` 枚举：`verify_failed` / `wrong_page` / `weak_support` / `never_verified` / `no_quote` / `no_source`

## 8. media.json（图片）

| 字段 | 说明 |
|---|---|
| `node_id` | 对应节点 |
| `access` | `file` 本地有图 / `link` 外链 / `login` 需登录 / `unreachable` 网络不可达 / `none_rank` 等级低未配 / `none_obj` 无实物 |
| `url` / `page_url` | 直链 / 文件页 |
| `file` | 本地路径 |
| `license` / `credit` | 授权与署名 |
