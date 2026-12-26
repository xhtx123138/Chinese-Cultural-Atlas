# 前端开发文档（docs/frontend.md）

> **v1 历史存档（2026-10-19）**：本文件描述的是旧 ECharts 前端，**已作废**，不要按它生成。
> 新前端是「文脉山河」：见 `课题8-v2/docs/05-前端-文脉山河.md` 与 `课题8-v2/frontend/`。

> 课题 8　文化主题关联地图　·　目标：挑战层（优秀线）　·　版本 v1.0　·　2026-10-17
> 消费者：Codex（一次生成前端 4 个文件）　·　**唯一权威**：`docs/INTERFACE_CONTRACT.md`（路径 / 字段 / 枚举逐字照抄，冲突以它为准）

## 0. 一页看完（Codex 先读这里）

| 项 | 规定 |
|---|---|
| 技术栈 | 纯 HTML + CSS + 原生 JS（ES6）+ ECharts 5.x。**禁止** Vue / React / jQuery / Bootstrap / npm / webpack / vite |
| 文件 | **自己写的只有 4 个**：`index.html`、`style.css`、`graph.js`、`panel.js`；`vendor/echarts.min.js` 是第三方库拷贝，不算自己写的 |
| 请求 | 只写相对路径 `/api/...`，不许写 `127.0.0.1:5000`（上服务器必白屏） |
| 成功判断 | **只看 `code`**：`0` 成功、`1` 失败。**不看 HTTP 状态码**（业务错误也是 200） |
| 失败文案 | 读 `data.error_type`（9 种，见 §10.3），不许自己编 |
| 点节点 | **不发请求**，直接用 `/api/graph` 已返回的字段 |

| 场景 | 方法 + 路径 | 参数 |
|---|---|---|
| 主题列表（推荐按钮、角标） | `GET /api/topics` | 无 |
| 关系图 | `GET /api/graph` | `topic`（必填）、`types`、`relations`、`status`、`analyze` |
| 点连线看依据 | `GET /api/evidence/<edge_id>` | 路径是**边 id**，如 `e0001` |
| 提交纠错 | `POST /api/corrections` | 见 §4 |
| 加节点 / 加边 | `POST /api/nodes`、`POST /api/edges` | 见 §5 |
| 抓取 / 校核 | `POST /api/auto_fetch`、`GET /api/fetch_candidates`、`POST /api/fetch_candidates/<id>/review` | 见 §6 |
| 图算法 / 角标 / 健康 | `GET /api/analyze`、`GET /api/stats`、`GET /api/health` | `topic`、`metric`、`from`、`to` |
## 1. 页面结构

**1.1 四个文件的职责边界**（防止 Codex 把逻辑全塞进一个文件）：

| 文件 | 负责 | 不负责 |
|---|---|---|
| `index.html` | DOM 骨架与全部 **id**；`<head>` 防闪烁内联脚本；引入 `vendor/echarts.min.js` | 不写业务逻辑；不写行内 `style`（防闪烁除外） |
| `style.css` | 两套 CSS 变量、布局、组件、媒体查询 | 不含 JS；不出现颜色字面量 |
| `graph.js` | **唯一**持有 `myChart` 与 `nodes/edges` 缓存；`api()` 封装；渲染 / 筛选 / 高亮 / 桥边 / `resize` / 主题重建 | 不直接改面板 DOM（只调 `CG.Panel`） |
| `panel.js` | 右侧面板、纠错表单、手动添加、抓取校核、toast | 不直接调 ECharts；不自己请求 `/api/graph` |

四个文件只通过**一个**全局命名空间说话（`AGENTS.md`：不污染全局；名字写死）：

```js
window.CG = {
  Api:   { get(path), post(path, body) },                  // graph.js 定义
  state: { topic:'', nodes:[], edges:[], nodeMap:new Map(), edgeMap:new Map(),
           filters:{ types:[], relations:[], status:'' }, bridgeSet:new Set() },
  Graph: { rebuild(), highlight(term) },                   // graph.js 对外
  Panel: { showNode(n), showEdge(e), close(), toast(m,t) }  // panel.js 对外
};
```
必须存在的 id：`#inp-topic` `#btn-query` `#btn-theme` `#stat-badge` `#chart` `#panel` `#panel-body` `#btn-panel-close` `#mask` `#filter-types` `#filter-relations` `#filter-status` `#btn-add` `#btn-review` `#empty` `#skeleton` `#toast`；引入顺序 `vendor/echarts.min.js` → `graph.js` → `panel.js`（本地库挂了用 `window.echarts || document.write(...)` 兜底一次 CDN）。

**1.2 桌面线框图**（≥1224px）：

```
┌──────────────────────────────────────────────────────────┐
│ 顶部 56px  [ 主题输入 ]  [ 查询 ]  [ 深色 ]   已收录 192 条  │
├────────────────────────────────────────┬─────────────────┤
│  关系图 #chart                          │ 面板 360px       │
│  ECharts force / roam / draggable       │ 兰亭集序         │
│    o------o                            │ 书法作品 · 东晋   │
├────────────────────────────────────────┴─────────────────┤
│ 筛选 [ 类型 v ] [ 关系 v ] [ 状态 v ]  [ 手动添加 ] [ 抓取 ] │
└──────────────────────────────────────────────────────────┘
```

**1.3 手机线框图**（<768px）：

```
┌──────────────────────┐        ┌──────────────────────┐
│ [兰亭 ] [查询]        │        │  关系图（被遮住上半）  │
├──────────────────────┤        │══════════════════════│ ← #mask
│   关系图（占满高度）   │  →点   │ 底部面板 translateY  │
├──────────────────────┤  节点  │ 兰亭集序      [关闭]  │
│    [ 手动添加 ]       │        │ ……                   │
└──────────────────────┘        └──────────────────────┘
```
## 2. 关系图（ECharts 力导向）

**2.1 `type` 六类配色**（六值互不相同、低饱和，久看不刺眼）：

| `type` | CSS 变量 | 浅色 | 深色 | 理由 |
|---|---|---|---|---|
| 文献 | `--node-doc` | `#4C7A8C` | `#6FA3C4` | 青灰，旧纸书影 |
| 书法作品 | `--node-work` | `#B1543C` | `#D0705A` | 砖红，对应朱印 |
| 临本 | `--node-copy` | `#D08C34` | `#E0A24B` | 琥珀，与红拉开 |
| 人物 | `--node-person` | `#5B8C5A` | `#7FB47C` | 竹绿 |
| 地点 | `--node-place` | `#7A6BA8` | `#9A8CC8` | 紫 |
| 事件 | `--node-event` | `#B5607E` | `#D08298` | 玫红 |

JS 里统一从 CSS 变量取色，**不许在 JS 再写一遍十六进制**：`const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();`

**2.2 三组映射**（写死，别自己发挥）：

| 数据字段 | 映射到 | 取值 |
|---|---|---|
| `weight` | `symbolSize` | `20 + weight * 40` |
| `status` | `lineStyle.type` | `已核对`→`solid`、`待核对`→`dashed`、`存疑`→`dotted` |
| `confidence` | `lineStyle.width` | `1 + confidence * 3` |
| `relation` | `edgeLabel.formatter` | 原样显示，如"临摹" |
| `status` | 节点描边 | `已核对` 2px；`待核对` 1px；`存疑` 1px + `opacity .6` |

**2.3 关键配置片段**（片段即可，不是整页）：

```js
const NODE_COLOR = { '文献': cssVar('--node-doc'), '书法作品': cssVar('--node-work'),
  '临本': cssVar('--node-copy'), '人物': cssVar('--node-person'),
  '地点': cssVar('--node-place'), '事件': cssVar('--node-event') };

function buildOption(nodes, edges) {
  return {
    tooltip: { trigger: 'item' },
    series: [{
      type: 'graph', layout: 'force', roam: true, draggable: true,
      force: { repulsion: 320, edgeLength: [80, 160], gravity: 0.08 },
      categories: Object.keys(NODE_COLOR).map(t => ({ name: t })),
      label: { show: true, fontSize: 12, color: cssVar('--color-text') },
      edgeLabel: { show: true, fontSize: 10, color: cssVar('--color-text-2'),
                   formatter: p => p.data.relation },
      data: nodes.map(n => ({
        id: n.id, name: n.name, category: n.type,       // id 必须给，边靠它连
        symbolSize: 20 + (n.weight ?? 0.5) * 40,        // analyze=0 时没有 weight
        itemStyle: { color: NODE_COLOR[n.type] || cssVar('--color-text-2'),
          borderWidth: n.status === '已核对' ? 2 : 1,
          borderColor: n.status === '存疑' ? cssVar('--color-warn') : NODE_COLOR[n.type],
          opacity: n.status === '存疑' ? .6 : 1 }
      })),
      links: edges.map(e => ({
        id: e.id, source: e.source, target: e.target,   // 名字正好对上，不用转换
        lineStyle: { type: { '已核对':'solid','待核对':'dashed','存疑':'dotted' }[e.status] || 'dashed',
          width: 1 + (e.confidence ?? 0.5) * 3, color: cssVar('--color-line'), curveness: .08 }
      }))
    }]
  };
}
myChart.setOption(buildOption(CG.state.nodes, CG.state.edges), true);  // 第二个 true 很重要
```
**2.4 常见坑**：① **`#chart` 没高度 → 图不出来**，桌面 `height:100%`（父级 grid/flex 撑开）、手机 `calc(100dvh - 112px)`，不是 ECharts 坏了，是容器高 0；② **`weight` 缺失算出 `NaN`**，`analyze=0` 时后端不返回 `weight`/`community`，`20 + n.weight*40` 得到 `NaN`、节点整个消失，必须 `?? 0.5`；③ **筛选后旧节点还在**，`setOption(option)` 是合并，必须 `setOption(option, true)`；④ **切主题报 `instance already initialized`**，见 §7.4。
## 3. 交互

**3.1 点节点 → 面板（不发请求）**：`/api/graph` 已经给全了 `name`、`type`、`dynasty`、`status`、`source_title`、`source_url`、`evidence_count`，再请求一次纯属给自己加 bug。点击事件只注册一次：

```js
myChart.on('click', p => {
  if (p.dataType === 'node') CG.Panel.showNode(CG.state.nodeMap.get(p.data.id));
  if (p.dataType === 'edge') CG.Panel.showEdge(CG.state.edgeMap.get(p.data.id));
});
```
渲染一律用 `textContent` / `createElement`，**不许拼 `innerHTML`**——`quote` 和 `name` 里有网上抓来的文本，一条带 `<script>` 的文本就能把页面搞坏。

**3.2 点连线 → `GET /api/evidence/<edge_id>`：**

```js
async showEdge(edge) {
  this.open(); this.skeleton();                      // 先出骨架，别留白
  try {
    const d = await CG.Api.get(`/api/evidence/${encodeURIComponent(edge.id)}`);
    this.renderEvidence(d);                          // d.edge / d.evidence / d.chain / d.tag
  } catch (err) { this.renderError(err); }
}
```
三个**必须**记住的点：① **`data.evidence` 是数组**，不是字符串，要 `d.evidence.map(...)`；写成 `d.evidence.quote` 会拿到 `undefined`；② **`data.edge.evidence` 是另一回事**，那是一句话摘要（字符串），同名不同层，本项目最容易写错的一处；③ `evidence` 为空数组时 `tag` 为 `暂无依据`，显示灰字"暂无依据"，**绝不许前端自己编一句话填上**。

`evidence[]` 渲染：`quote` **完整显示、不许截断成"……"**（超长用 CSS 限高 + 展开）；`source_title` + `locator` 拼成"《石渠宝笈》卷三"；`source_url` 有值才做 `<a target="_blank" rel="noopener">`；`quote_type` 做小徽章，**`推断` 必须用 `--color-warn` 显著标黄**；`similarity` 非 `null` 才显示"匹配度 0.71"；`verified=1` 打绿勾"已核原文"。`tag` 三色：`依据充分`→`--color-success`（绿）、`单一依据`→`--color-warn`（黄）、`暂无依据`→`--color-text-2`（灰）。

**3.3 筛选**（对应 `/api/graph` 查询参数，**重新请求后端**，不要前端过滤）：

```js
const q = new URLSearchParams({ topic: CG.state.topic });
if (types.length)     q.set('types', types.join(','));         // 人物,书法作品
if (relations.length) q.set('relations', relations.join(',')); // 临摹,收藏
if (status)           q.set('status', status);                 // 已核对 / 待核对 / 存疑
const d = await CG.Api.get(`/api/graph?${q}`);                 // URLSearchParams 自动编码中文
```
参数是 `types`、`relations`、`status`（复数那个是 `types`，别写成 `type`）。**筛节点时后端已保证不返回悬空边，前端不要再自己删边**：前端删一遍等于把后端的保证重实现一遍，还容易删错（`links.source` 是 id，`data.name` 是名字，比错了整批边都会消失）。`analyze=0` 首屏更快，但 `weight`/`community` 没了，节点统一 40px。

**3.4 搜索高亮**（不发请求）：

```js
function highlight(term) {
  const hit = n => term && n.name.includes(term);
  myChart.setOption(buildOption(
    CG.state.nodes.map(n => hit(n) ? { ...n, _hl: true } : { ...n, _dim: term ? .25 : 1 }),
    CG.state.edges), true);
}
```
命中节点加一圈 `--color-primary` 的 `borderWidth: 3`，未命中 `opacity: .25`；`term` 为空恢复。

**3.5 `bridges` 桥边（不许用虚线）：**

```js
const a = await CG.Api.get(`/api/analyze?topic=${encodeURIComponent(CG.state.topic)}&metric=bridges`);
a.bridges.forEach(pair => pair.forEach(id => CG.state.bridgeSet.add(id)));  // 二维数组，双层循环
```
`bridges` 是**数组的数组**（`[["e0003","e0011"]]`），只写一层 `for` 会拿到数组本身。

**画法有硬规定**：桥边改成 `width: 4.5`、`color: var(--color-warn)`、`symbol: ['none','arrow']`，**绝不能用 `type:'dashed'`**——`待核对` 已经占用了虚线这一通道，两个都用虚线，用户会把"算法觉得脆弱的边"误读成"还没核对的边"。这条裁决写在 `INTERFACE_CONTRACT.md` §1.4.2，前端不许改。tooltip 加一句"桥边：删掉它图就断"——答辩最能加分的一处。

**3.5.1 孤立节点（`isolated`）不许藏、也不许硬连：**

`/api/analyze` 会返回 `isolated: ["n0038"]`（没有任何边的节点，比如"绍兴兰亭""昭陵"这类地点）。处理规则：

| 做法 | 允许 |
|---|---|
| 灰显（`opacity: .45`）+ 节点上方标"未关联" | ✅ |
| 图例/角标提示"本图有 2 个未关联节点" | ✅ |
| 为了让图好看，悄悄 filter 掉 | ❌ 这是掩盖数据缺口 |
| 前端自己补一条线把它连上 | ❌ 越过数据，属于造假 |

> 宁可图上有个孤零零的点，也不要一条编出来的线。这一条写进验收清单（§12）。


**3.6 `path` 关联链：**

```js
const d = await CG.Api.get(`/api/analyze?topic=${encodeURIComponent(CG.state.topic)}&metric=path&from=${from}&to=${to}`);
if (d.path.length === 0) CG.Panel.toast('两节点之间暂未发现关联链', 'info');  // 不是错误
else d.path.hops.forEach(h => renderHop(h));   // {edge_id, relation, from, to}
```
`length=0`、`hops=[]` 且 `code:0` 是正常结果，**别当错误弹红框**。
## 4. 纠错表单

**4.1 字段与校验规则：**

| 输入框 | 提交键 | 必填 | 前端校验 |
|---|---|---|---|
| 对象类型 | `target_type` | 是 | 只能 `edge` / `node` |
| 对象 id | `target_id` | 是 | 自动填入（如 `e0001`），可设为只读 |
| 改哪个字段 | `field` | 是 | 白名单：边 `relation/status/evidence/source_url`；节点 `name/type/dynasty/status/source_url/source_title` |
| 原值 | `old_value` | 否 | 自动带上 |
| 新值 | `new_value` | 是 | `field` 是 `relation`/`type`/`status` 时**必须**从下拉选框里的枚举；否则 ≥1 字 |
| 理由 | `reason` | 是 | **去空格后 ≥5 字**，否则按钮禁用 |
| 提交人 | `submitter` | 否 | 默认 `anonymous` |

```js
if (form.fieldName === '') return '请选择要修改的字段';
if (form.reason.trim().length < 5) return '理由至少 5 个字，请写清依据（例：《宣和画谱》卷二著录为内府收藏）';
```
**常见坑**：那个"改哪个字段"的下拉框变量别叫 `field`，否则 `payload.field` 被覆盖，后端直接 `PARAM_INVALID`。叫 `fieldName`。

**4.2 提交与文案：**

```js
const body = { target_type, target_id, field: fieldName, old_value, new_value, reason, submitter };
const d = await CG.Api.post('/api/corrections', body);   // 成功 data: {id:7, status:"待处理"}
CG.Panel.toast(`已提交，待审核（编号 ${d.id}）`, 'ok');   // 只能说这句
```
成功后**只能**提示"**已提交，待审核**"（可带编号），并跟一句"审核通过后该记录会降为『待核对』"。**绝对不能**出现"修改成功""已修改""已保存"——数据要等 `POST /api/corrections/<id>/review` 审核才变。理由是给评审看的文化准确性证据，不是装饰。
## 5. 手动添加（两步，顺序不能反）

```js
let pendingNodeId = null;
const n = await CG.Api.post('/api/nodes', { topic: CG.state.topic, name, type, dynasty,
  source_url, source_title, status: '待核对' });
pendingNodeId = n.id;                 // 只能用后端给的，不许自己拼 n0043
showStep2();                          // 第二步表单把 source 填成 pendingNodeId

await CG.Api.post('/api/edges', {     // 边 + 依据一次写完
  topic: CG.state.topic, source: pendingNodeId, target: CG.state.selectedNodeId,
  relation: '记载', status: '待核对', confidence: 0.6, evidence: quote.slice(0, 60),
  evidence_list: [{ quote, source_title, source_url, locator, quote_type: '著录' }]
});
```
三条硬规则：① **`evidence_list` 必须和边在同一次请求里**，不许拆成"先建边再补证据"（中间断网会出现"边有了、依据丢了"，这条边永远标不上已核对）；② `evidence_list[].quote` 不能为空；③ 想标 `status:"已核对"` 就必须有依据，否则 `EVIDENCE_REQUIRED`，默认先存 `待核对`。

错误提示显示在表单内的 `#form-error`，**别用 `alert`**（挡住面板，手机上还顶掉键盘）：`DUPLICATE` → 显示后端 `message`（带已有 id）+"已存在，可直接连边"；`PARAM_MISSING` → 给 `data.field` 指向的输入框加红框 `.is-error`；`PARAM_INVALID` → "类型只能选：文献、书法作品、临本、人物、地点、事件"；`EVIDENCE_REQUIRED` → "请先补充依据，或把状态改为待核对"。
## 6. 抓取校核（面板内区域，不单独开页）

```js
const r = await CG.Api.post('/api/auto_fetch', { topic: CG.state.topic, keyword, source: 'wikisource', limit: 5 });
CG.Panel.toast(`已抓 ${r.fetched} 条，待校核`, 'ok');   // 抓回来的东西不会直接进图
const d = await CG.Api.get(`/api/fetch_candidates?status=${encodeURIComponent('待校核')}&topic=${encodeURIComponent(CG.state.topic)}`);
d.candidates.forEach(c => renderCard(c));              // raw_preview / cleaned_preview 并排
```
```css
.diff { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.diff pre { white-space: pre-wrap; word-break: break-all; max-height: 200px; overflow: auto; }
@media (max-width: 767px) { .diff { grid-template-columns: 1fr; } }  /* 手机上下堆叠 */
```
左 `raw_preview` 用 `--color-danger` 边框、右 `cleaned_preview` 用 `--color-success` 边框，标题写"清洗前 / 清洗后"。**这一屏就是答辩时证明"清洗真做了"的证据。** `FETCH_FAILED` → "抓取失败，可稍后重试或手动添加"，**不要自动重试 3 次**（后端单次已 15s 超时）。

采纳 `POST /api/fetch_candidates/<候选数字id>/review` `{action:"accept", node_id, target_id, relation, reviewer, review_note}`；丢弃 `{action:"reject", reviewer, review_note}`，**`review_note` 必填**，空着前端就不让点并提示"请写清为什么不要（这也是数据质量记录）"。路径里的 `<id>` 是候选数字 id（如 `31`），不是边 id。成功后移除卡片，提示"已采纳，刷新关系图后可看到（状态：待核对，虚线）"。
## 7. 深浅色

**7.1 两套完整变量**（背景 / 文字 / 边框 / 主色 / 节点六色 / 遮罩）：

```css
:root, :root[data-theme="light"] {
  --color-bg:#F5F8FC; --color-surface:#FFFFFF; --color-text:#1B2A3A; --color-text-2:#5A6B7D;
  --color-border:#D8E2ED; --color-line:#B9C7D6; --color-primary:#2F6FB2; --color-primary-hover:#255A93;
  --color-success:#3E8E5A; --color-warn:#C08A2E; --color-danger:#C0453A;
  --color-mask:rgba(15,23,32,.45); color-scheme:light;
  --node-doc:#4C7A8C; --node-work:#B1543C; --node-copy:#D08C34;
  --node-person:#5B8C5A; --node-place:#7A6BA8; --node-event:#B5607E;
}
:root[data-theme="dark"] {
  --color-bg:#0D1520; --color-surface:#16202C; --color-text:#E6EDF3; --color-text-2:#9BAAB9;
  --color-border:#27333F; --color-line:#3A4757; --color-primary:#4E9BE0; --color-primary-hover:#6FB2EE;
  --color-success:#6FBF8B; --color-warn:#E0B054; --color-danger:#E07A6E;
  --color-mask:rgba(0,0,0,.62); color-scheme:dark;
  --node-doc:#6FA3C4; --node-work:#D0705A; --node-copy:#E0A24B;
  --node-person:#7FB47C; --node-place:#9A8CC8; --node-event:#D08298;
}
html, body { background: var(--color-bg); color: var(--color-text); }
```

**7.2 首屏防闪烁**（`<head>` 最前面，在 `<link>` 之前）：

```html
<script>
(function () {
  try {
    var t = localStorage.getItem('theme');
    if (t !== 'light' && t !== 'dark')                 // 没存过 → 跟系统走
      t = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', t);
    document.documentElement.style.background = t === 'dark' ? '#0D1520' : '#F5F8FC';
  } catch (e) { document.documentElement.setAttribute('data-theme', 'light'); }
})();
</script>
```
除 §7.1 两组变量定义外，**这是唯一允许写死颜色值的地方**（内联脚本读不到 CSS 变量），两个值要与 `--color-bg` 一致。`try/catch` 不能省：禁用本地存储时 `localStorage` 直接抛异常，整个 `<head>` 挂掉就是白屏。

**7.3 切换与记忆：**

```js
function toggleTheme() {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem('theme', next);
  CG.Graph.rebuild();                    // ECharts 颜色是 JS 算的，必须重建
}
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => {
  if (!localStorage.getItem('theme')) {  // 用户没手动选过，才跟随系统
    document.documentElement.setAttribute('data-theme', e.matches ? 'dark' : 'light');
    CG.Graph.rebuild();
  }
});
```

**7.4 ECharts 换肤**（深色页上一条浅色图，就是漏了这一步）：

```js
function rebuild() {
  if (myChart) { myChart.dispose(); myChart = null; }   // 不 dispose 就内存泄漏
  myChart = echarts.init(document.getElementById('chart'), null, { renderer: 'canvas' });
  bindEvents();                                        // dispose 后事件也没了，必须重绑
  myChart.setOption(buildOption(CG.state.nodes, CG.state.edges), true);
}
```
**常见坑**：只 `dispose()` 不重绑事件 → 切一次主题后图点不动；只 `init()` 不 `dispose()` → 控制台报 `instance already initialized`，切 20 次主题后页面明显卡顿（每次漏一个 canvas + 一份 option）。
## 8. 移动端（<768px）

```css
@media (max-width: 767px) {
  .layout { display: block; }                  /* 不再左右分栏 */
  #chart { height: calc(100vh - 112px); height: calc(100dvh - 112px); }  /* 第一行兜底 */
  #panel {
    position: fixed; left: 0; right: 0; bottom: 0; top: auto; width: auto;
    max-height: 72vh; overflow-y: auto; border-radius: 16px 16px 0 0;
    border-left: none; border-top: 1px solid var(--color-border);
    transform: translateY(100%);               /* 收起：整体推到屏幕下方 */
    transition: transform .25s ease-out;       /* 用 transform，不触发重排 */
    z-index: 30; padding: 16px 16px 24px; overscroll-behavior: contain;
  }
  #panel.is-open { transform: translateY(0); } /* 弹出 */
  #mask { position: fixed; inset: 0; background: var(--color-mask); opacity: 0;
          pointer-events: none; transition: opacity .25s; z-index: 20; }
  #mask.is-open { opacity: 1; pointer-events: auto; }
  #btn-panel-close { position: sticky; top: 0; float: right; min-width: 44px; min-height: 44px; }
  body.panel-open { overflow: hidden; }        /* 面板开着时锁住背景滚动 */
}
```
- **弹层开/关各调一次 `myChart.resize()`**，否则图还按旧高度画；关闭有三个入口：`#btn-panel-close`、点 `#mask`、按 `Esc`。
- 触控：缩放拖动交给 ECharts（`roam: true` 自带单指拖、双指捏合），**别自己写手势识别**，大概率与页面滚动打架；面板内滚动加 `touch-action: pan-y`；手机上不要依赖 `hover`（`emphasis` 只在鼠标生效）。
- **点击区域 ≥44×44px**；正文 15px、面板标题 17px、按钮间距 12px 防误触。§9 的按钮 36px 是桌面值，手机用媒体查询覆盖成 44px——有意为之，不矛盾。
## 9. 样式统一：设计 token 表

```css
:root {
  --radius: 8px; --radius-sm: 4px; --radius-lg: 16px;
  --font-family: "Microsoft YaHei", "微软雅黑", "PingFang SC", "Hiragino Sans GB",
                 "Source Han Sans SC", "Helvetica Neue", Arial, sans-serif;
  --fs-12: 12px; --fs-14: 14px; --fs-16: 16px; --fs-18: 18px; --fs-20: 20px;
  --control-h: 36px;
  --sp-1: 4px; --sp-2: 8px; --sp-3: 12px; --sp-4: 16px; --sp-5: 20px;
  --sp-6: 24px; --sp-8: 32px; --sp-10: 40px;     /* 间距一律 4 的倍数 */
  --shadow-1: 0 1px 2px rgba(0,0,0,.06), 0 2px 8px rgba(0,0,0,.06);
  --z-header: 10; --z-mask: 20; --z-panel: 30; --z-toast: 40;
  --dur: .2s;
}
```

| Token | 值 | 用在哪 |
|---|---|---|
| `--radius` | 8px | 按钮、输入框、卡片、面板（**所有圆角都用它**） |
| `--font-family` | 微软雅黑 + fallback 链 | `body` 上设一次，子元素继承 |
| `--control-h` | 36px | 输入框、按钮同高，同行不歪 |
| `--sp-*` | 4/8/12/16/20/24/32/40 | 内外边距、gap，全用变量 |
| `--shadow-1` | 双层柔和阴影 | 面板、toast、弹层 |
| `--z-*` | 10/20/30/40 | 层级写死，禁止随手 `z-index: 999` |

规则：`.css` 里出现 `color:#xxx`、`#fff`、`rgb(...)` 一律算错，全走 `var(--x)`。例外只有两处（与 `AGENTS.md` 第 8 章一致）：① §7.1 的变量定义处；② §7.2 的内联脚本。
## 10. 三种状态与联调

**10.1 加载中**：查询按钮 `disabled` 并显示"查询中…"；`myChart.showLoading('default', {text:'正在生成关系图'})`；面板骨架屏（3 条 40% 宽、12px 高的灰条 + 呼吸动画）。收尾写在 **`finally`** 里，保证失败也能关掉加载态。

**10.2 空数据**：`NOT_FOUND` 或 `nodes.length === 0` 时显示 `#empty`："该主题暂无数据" + 三个推荐主题按钮。按钮来自 `/api/topics` 的 `data.topics`（取 `node_count` 最大的三个），**不许前端写死主题名**（库里没有的点进去还是空态，等于骗人）；`topics: []` 是空库、不是错误，显示"暂无主题，请先导入数据"并隐藏按钮。

**10.3 错误**（按 `error_type` 给文案，不能白屏）：

| `error_type` | 页面表现 |
|---|---|
| `PARAM_MISSING` | 给 `data.field` 指向的输入框加红框，"请填写 XXX" |
| `PARAM_INVALID` | 提示合法取值（三张枚举清单） |
| `NOT_FOUND` | 走空态（10.2） |
| `DUPLICATE` | 显示后端 `message`（含已有 id）+"已存在" |
| `EVIDENCE_REQUIRED` | "请先补充依据" |
| `DB_ERROR` / `INTERNAL` | "服务异常，请稍后再试"，控制台打完整错误 |
| `FETCH_FAILED` | "抓取失败，可稍后重试或手动添加" |
| `LLM_UNAVAILABLE` | **不弹任何错误**，静默降级（建议区显示"暂无 AI 建议"） |

**不白屏的四道保险**：① 所有 `await` 包 `try/catch`，`catch` 里至少 `CG.Panel.toast(err.message,'error')`；② `CG.Api` 里 `res.json()` 失败要转成 `{error_type:'INTERNAL'}` 再抛（后端没起来时拿到的是 HTML 报错页，一 `json()` 就抛，页面就卡在加载态）；③ **先成功再渲染**，新数据到手才替换 DOM，失败时保留上一张图；④ `window.addEventListener('error'|'unhandledrejection', ...)` 兜底显示顶部红条"页面出错，请刷新"。

**10.4 联调顺序**（别一上来就写界面）：

| 步 | 做什么 | 怎么算过 |
|---|---|---|
| 1 | 浏览器开 `http://127.0.0.1:5000/api/health` | 看到 `"code":0` |
| 2 | 开 `/api/topics` | 有主题、有 `verified_ratio` |
| 3 | 开 `/api/graph?topic=兰亭` | `nodes`、`edges` 非空 |
| 4 | **第 3 步的 JSON 存成本地常量并渲染** | 不等后端也能出图 |
| 5 | 接真接口 | 图能出来、能拖动 |
| 6 | 点连线 → `/api/evidence` | 面板出依据列表 |
| 7 | 纠错 / 加节点 / 加边 / 抓取校核 | 刷新后数据还在 |

第 4 步不新增文件：把 JSON 粘成 `graph.js` 里的 `MOCK_GRAPH` 常量，再加一个开关。

```js
window.DBG = { mock: false };            // graph.js 顶部
// 控制台切换（改完再点一次"查询"）：
DBG.mock = true;  document.getElementById('btn-query').click();   // 假数据
DBG.mock = false; document.getElementById('btn-query').click();   // 真接口
```
控制台排查三连：Network 筛 `api` → 看 **Response 里的 `code`**（Status 全是 200，没意义）→ 看 `data.error_type`。**交付前确认 `DBG.mock === false`**：默认 `true` 会在答辩现场"图能出来但数据是假的"，属于事故。

另外三个不在主线、但要有入口的接口：`GET /api/stats` → 顶部 `#stat-badge`"已收录 192 条 · 已核对 67%"（用 `total.records` / `total.verified_ratio`，别自己算）；`GET /api/candidates?topic=` → 面板"建议"折叠区，`missing_evidence` / `suggested_edges` / `llm_suggestions` **三块分开显示**，AI 那块必须带"AI 建议·未核实"红标签，每条只给"采纳"（跳到加边表单预填）和"忽略"，**不许一键全采纳**；`POST /api/import` → 数据组入口，带口令输入框，"预览"走 `?dry_run=1`，失败把 `data.errors` 逐条列出。
## 11. 验收清单（逐条勾）

- [ ] 打开首页 3 秒内出图，六类节点颜色肉眼可分
- [ ] 查"兰亭"：节点、边、连线上的 `relation` 文字都正常
- [ ] 点节点 → 面板立刻出现，Network 里**没有任何新请求**
- [ ] 点连线 → **1 秒内**出面板，`evidence` 逐条显示、**引文没被截断成"……"**
- [ ] `tag` 三色正确：依据充分绿 / 单一依据黄 / 暂无依据灰
- [ ] 筛选 `types` / `relations` / `status` 后没有悬空边（前端没私自删边）
- [ ] 搜索词高亮命中节点，清空后恢复；**桥边是粗线+警示色+箭头（不是虚线）**；关联链能显示 A→B 的每一跳
- [ ] 孤立节点灰显并标"未关联"，**没有被 filter 掉，也没有被前端硬连**
- [ ] 纠错：理由 4 个字被拦；提交后只出现"已提交，待审核"，**全页搜不到"修改成功"**
- [ ] 手动添加：先节点后边，边带 `evidence_list`，Network 里只有 2 个请求
- [ ] 抓取校核：raw/cleaned 左右并排；丢弃时 `review_note` 空着点不动
- [ ] `analyze=0` 时节点不消失（`weight` 缺失有兜底）
- [ ] **手机竖屏不横向滚动**（`document.documentElement.scrollWidth === clientWidth`）
- [ ] 手机上面板从底部弹出，遮罩可点关，关闭后图恢复全屏
- [ ] 横竖屏来回切，图不错位（`resize` 有监听）
- [ ] **深色模式刷新后仍是深色**，首屏无白闪
- [ ] 断网 / 后端停掉 / 接口返回非 JSON：有提示，**不白屏**
- [ ] 空主题显示"该主题暂无数据" + 三个推荐按钮
- [ ] 连续切 20 次主题：控制台无 `instance already initialized`、无明显卡顿

## 12. 自查：这份文档够不够 Codex 一次生成前端代码？

| Codex 需要什么 | 本文档落点 | 够不够 |
|---|---|---|
| 页面几块、id 叫什么 | §1（id 清单 + 两版线框） | 够 |
| 四个文件谁写什么、怎么互相调用 | §1.1（`window.CG` 一个命名空间、四个成员） | 够 |
| ECharts 具体配置 | §2.3 可粘贴片段 + §2.1 颜色表 + §2.2 映射表 | 够 |
| 每个交互请求哪个接口、参数叫什么 | §0 速查表 + §3–§6 | 够 |
| 出错显示什么字 | §10.3 九种 `error_type` 文案表 | 够 |
| 颜色 / 圆角 / 字号 / 间距 | §7.1 两套变量 + §9 token 表 | 够 |
| 手机上怎么变 | §8（具体到 CSS 属性与断点） | 够 |
| 先做什么后做什么 | §10.4 七步 + 控制台切换 | 够 |

**仍缺的（要 Codex 自己定，或后续补）**：

1. **视觉稿**：配色、间距、圆角齐了，但没有图标库、插画、空态配图。建议纯 CSS 画，别引第三方图标库——多一个 CDN 就多一个现场挂掉的可能。
2. **力导向参数只是起点值**：`repulsion: 320` 在 40 个节点时合适，100 个节点会挤成一团（先调到 500–800，再调 `edgeLength`），必须在真实数据上再调一轮。
3. **超长证据的排版**：只规定了"不截断 + 限高 + 展开"，折叠几行（建议 6 行）没定死。
4. **`bridges` 元素语义已裁决**：`networkx.bridges` 原生返回节点对，但契约（`INTERFACE_CONTRACT.md` §3.10）要求返回**边 id**，因此后端 `graph_analysis.py` 负责反查成 id（`backend.md` §6.2 已写死）。前端仍建议联调时 `console.log` 一次确认；**若真拿到节点 id，改后端，不许前端私改**。
5. `POST /api/import`、`/api/candidates` 只给了入口和硬要求，交互细节没展开——不是主流程，放 P2 之后。
