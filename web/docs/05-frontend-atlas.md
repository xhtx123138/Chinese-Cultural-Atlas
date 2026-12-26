# 前端：文脉山河 v2

> 设计依据：根目录 `文脉山河-前端UI提示词.md`（**不改它的视觉方向**）
> 代码：`frontend/`　·　技术栈：React 18 + TypeScript + Vite + d3-geo
> 数据：默认 `frontend/src/data/*.json`（由 `tools/build_ui_data.py` 生成）；可选接后端 `/api/ui/*`

---

## 1. 已实现页面

![首页](screenshots/home.png)

![词条页](screenshots/entry.png)

| 路由 | 页面 | 说明 |
|---|---|---|
| `/` | 首页 · 山河舆图 | 品牌、搜索、四个筛选、地图、热门条目、当前筛选、地点索引 |
| `/search?q=` | 检索结果 | 左结果列表 + 右地图；支持 `fuzzy/relation/block/focus`；空结果给推荐 |
| `/entry/:id` | 词条页 | 背景水墨/巨字/竖排；标题、元信息、摘要；生平行迹、代表作品、关联词条；关系图谱（ego/全景）；地理足迹；出处；纠错入口 |
| `*` | 404 | “此地无碑” |

---

## 2. 目录

```
frontend/
├── index.html
├── package.json
├── vite.config.ts
├── tsconfig.json
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── types.ts
    ├── data.ts                 ← 静态数据入口
    ├── data/                   ← entries/places/relations/topics/facets + china.geo.json
    ├── lib/
    │   ├── search.ts           ← 检索/筛选/关联一跳
    │   └── format.ts           ← 颜色/高亮/置信度文案
    ├── components/
    │   ├── TopBar.tsx
    │   ├── SearchBox.tsx
    │   ├── FilterChips.tsx
    │   ├── ChinaMap.tsx
    │   └── RelationGraph.tsx
    ├── pages/
    │   ├── Home.tsx
    │   ├── SearchPage.tsx
    │   ├── EntryPage.tsx
    │   └── NotFound.tsx
    └── styles/
        └── app.css
```

---

## 3. 数据

- `src/data/entries.json`：72 条 Entry（人物/地点/作品/事件）。
- `src/data/places.json`：10 个地图点（黄州 4、庐山 4、绍兴兰亭、昭陵）。
- `src/data/relations.json`：69 条关系。
- `src/data/topics.json`：3 个主题卡。
- `src/data/facets.json`：朝代/类型/体裁/来源筛选项。
- `src/data/china.geo.json`：35 个省级单元 + 南海诸岛（DataV 演示底图；上线前换标准地图并标注审图号）。

重新生成：

```powershell
python 课题8-v2\tools\build_ui_data.py
python 课题8-v2\tools\sync_frontend_data.py
```

脚本会重写 `data/ui/*.json`，再把五个 JSON 同步到 `frontend/src/data`；然后 `pnpm build`。

---

## 4. 关键交互

### 4.1 搜索与四个筛选

- 搜索：名称、别名、朝代、类型、体裁；`fuzzy=1` 时加摘要/标签/作品名。
- 关联搜索：沿关系边扩展一跳，结果标注“关联自 X”。
- 屏蔽朝代：多选，地图/结果/图谱同步排除。
- 专注搜索：人物/地点/作品/事件/体裁；`体裁` 用 `genre` 字段。
- 四个状态写入 URL：`?q=&fuzzy=1&relation=1&block=宋,明&focus=人物`，刷新可还原。

### 4.2 地图

- 投影：`d3-geo` 的 `geoConicEqualArea`（标准纬线 25°/47°，中央经线 105°E）。
- 省份：DataV GeoJSON；部分环方向与 d3 相反，`ChinaMap` 会按面积自动翻转，避免“整个地球减去省界”。
- 墨点：按主题色（兰亭朱砂/黄州青绿/庐山赭石），同坐标点小角度散开；标签只显示 4 个主点，其余 hover。
- 点大小：`5 + sqrt(topic_count) * 1.15`；悬浮显示地名/今地名/主题/代表诗人。
- 点击：进入词条；如果地点没有独立词条，进入该地点的检索结果。

### 4.3 词条页

- 背景：纸纹、右上水墨圆、巨大单字（行楷）、朱砂小印、右侧竖排淡墨诗句。
- 生平行迹：`timeline[]`；空缺显示“暂无系年数据”。
- 代表作品：`works[]`；有 `line` 时显示引文，链接到对应词条。
- 关联词条：`relations[]`；按类型色点。
- 关系图谱：ego（中心 + 8 邻居）/ 全景（同主题最多 20 节点）；点击跳转。
- 地理足迹：`places[]` 小地图；没有坐标时提示补 `lon/lat`。
- 出处：`sources[]` 可点外链；状态/置信度显示。
- 纠错：弹窗提交，演示版写 localStorage；后端在时 POST `/api/corrections`。

---

## 5. 视觉

- 色：宣纸 `#F7F4EA`、纸白 `#FFFDF6`、墨 `#1F261F`、青绿 `#4D7A66`、朱砂 `#A8442F`、赭石 `#8A6A3A`、黛蓝 `#3F5A6B`。
- 圆角 2px；描边 1px；阴影极轻；纸纹噪点 opacity .045；无紫色渐变/玻璃拟态/大圆角。
- 字体：标题 `LiSu/STLiti/STKaiti`；正文 `Songti SC/STSong/SimSun`；注释 `KaiTi/STKaiti`；巨字 `STXingkai/KaiTi`。
  - 这些是系统字体，不能随网页分发；无字体时按 fallback 降级，不打包 `.ttf`。
- 响应式：≥1200 双栏；860–1200 单栏 + 侧栏横排；<860 顶栏纵向、地图 55vh、隐藏竖排诗句；<560 字号缩小。

---

## 6. 运行 / 构建

```powershell
cd 课题8-v2\frontend
pnpm install
pnpm dev        # http://127.0.0.1:5173
pnpm build      # 产出 dist/
pnpm preview    # http://127.0.0.1:5174
```

接后端（可选）：

```powershell
$env:VITE_API_BASE="http://127.0.0.1:5000/api"
pnpm dev
```

> 目前 `data.ts` 直接用静态 JSON，不需要 `VITE_API_BASE`；接后端时把 `data.ts`/`search.ts` 换成 `fetch('/api/ui/...')` 即可，页面组件不用改。

---

## 7. 与 UI 提示词的差异（有意为之）

| 提示词原稿 | 实现 | 原因 |
|---|---|---|
| 4 类节点：人物/地点/作品/体裁 | 5 类：人物/地点/作品/事件 + `genre` 体裁筛选 | 旧数据有 5 个事件节点；不丢数据。事件用黛蓝，小一号 |
| 关系图用 d3-force | 自写径向布局（ego/全景） | 节点 < 20，径向更稳定；不引入额外依赖 |
| `Entry.type` 4 值 | 5 值 + `subtype` 保留六类 | 与 legacy 数据可追溯 |
| 地图用标准地图 | DataV 简化 GeoJSON + 审图号提示 | 课程演示；上线前替换 |
| 深色模式 P2 | 未实现，保持宣纸质感 | 跟提示词一致 |

---

## 8. 已知限制

1. 地图底图是简化 GeoJSON，未做标准地图审图；正式提交前要换。
2. 字体依赖系统；没有隶书/行楷的机器会降级，品牌字标可后续做 SVG。
3. 关系图只显示 8/20 个节点；完整关系在“关联词条”列表。
4. 搜索是字面匹配，不做语义/拼音；同义异形靠 `aliases`。
5. 纠错演示版写 localStorage；接后端后走 `/api/corrections`。
6. 时间轴数据来自边/年份提示，不完整；不要把它当“生平年表定论”。

---

## 9. 验收

- [ ] 首页 1440×900 无横向滚动；地图完整可见；四个筛选可用。
- [ ] 搜索“兰亭”得到 28 条；点结果进词条。
- [ ] 词条页：标题/元信息/摘要/时间轴/作品/关联/图谱/小地图/出处都有。
- [ ] 关系图 ego/全景可切换；点击节点跳转。
- [ ] 手机 375px：顶栏不挤、地图 55vh、词条页单栏。
- [ ] `pnpm build` 无 TS 错误；`dist/` 可被 Nginx 直接服务。
- [ ] 断网（静态数据）仍能看首页/词条；接后端时后端挂掉有错误态（待接）。
