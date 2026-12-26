# 文脉山河 · 课题8 v2

> **V3 交付包说明**：本目录是 `课题8-v2/` 的统一产物（文档、数据、前端、后端、工具），**不含采集程序**。
> 采集程序在 `..\01-采集程序\`；下文出现的 `crawler/` 路径请替换为 `..\01-采集程序\src\`。

> 《移动信息化》课程项目 · 文化主题关联地图 · 目标：挑战层
> 前端：文脉山河（React + 地图 + 关系图谱）　后端：Python 标准库 HTTP + JSON 数据（可部署 2C2G）　采集：本地 Web UI（零依赖）
>
> 本地 Windows：双击 `启动网页.bat`（内置 exe，无需 Python）；或解压 `wenmai-web-local-Windows.zip`。
> 服务器：`wenmai-web-2C2G.zip`（Linux + Python3 + Nginx + systemd）。
> **已上线：** <http://<YOUR_SERVER_IP>:5008/>（共享服务器 5008 直连；部署记录在 `../服务器部署记录.md`）

---

## 这是什么

输入一个人物、作品、地点或主题，看到：

- 一张**中国地图**：相关地点按主题着色，点墨点进词条；
- 一张**关系图谱**：人物/地点/作品/事件之间的关系，可切换“自我中心 / 全景”；
- 一个**词条页**：生平行迹、代表作品、关联词条、地理足迹、出处；
- 一个**采集台**：从给定链接抓文字/图片，清洗、算置信度、DeepSeek 辅助、人工复核、打包导入。

---

## 现在有什么（2026-10-19）

![首页](docs/screenshots/home.png)

![词条页](docs/screenshots/entry.png)

![数据校对](docs/screenshots/web-curate.png)

![3D 展厅](docs/screenshots/web-exhibition.png)

![小游戏](docs/screenshots/web-games-v2.png)

![数据导入](docs/screenshots/web-admin.png)

| 部分 | 状态 |
|---|---|
| 前端 `frontend/` | ✅ `pnpm build` 通过；首页/搜索/词条/关系图/小地图；默认从 `/api/ui/bootstrap` 取数，接口失败回退静态 |
| 数据 `data/` | ✅ 网页数据 84 词条 / 11 地点 / 75 关系 / 4 主题（141 条 legacy + 人工 docx 增量）；导入继续扩充 |
| 采集台 `crawler/` | ✅ 独立在 `..\01-采集程序\`；采集/清洗/置信度/DeepSeek/复核/打包 |
| 网页导入 | ✅ `/admin` 上传 zip；`POST /api/import/package`；导入后刷新即见新词条/地图挂靠点 |
| 数据校对 | ✅ `/curate` 可改词条/关系状态（需 `REVIEW_TOKEN`）；`/entry/...` 有“去校对” |
| 3D/游戏 | ✅ `/exhibition` 3D 展厅；`/games` 六种小游戏（限时/连击/配对/年表/地图定位） |
| 图片授权 | ✅ 10 张人工图已确认授权（2026-10-20），见 `docs/07` |
| 地名经纬度 | ✅ `backend/geo.py` + `data/geo/gazetteer.json`；导入新主题/地点自动补地图点，见 `docs/08` |
| 后端 `backend/` | ✅ `server.py` 零依赖生产后端 + `server-dist/` Windows exe；端口占用自动换 |
| 部署 `deploy/` | ✅ Nginx + systemd + 腾讯云 2C2G 步骤；共享服务器 5008 已上线 |
| 已核对数据 | ❌ 0 条；17 条边有引文；这是当前最大缺口 |
| 旧 `docs/test.md` | ⛔ 不再维护（数字是假的） |

---

## 快速启动（本地成品）

### 1）一键启动网页

```powershell
# 在 成品/网页-Windows 目录
.\启动网页.bat
# 或
cd backend
$env:IMPORT_TOKEN="test-token"
python server.py
```

浏览器打开 `http://127.0.0.1:5000/`；导入页 `http://127.0.0.1:5000/admin`。

> `启动网页.bat` 直接用 `backend/server-dist/` 里的 Windows exe，**不需要 Python**。
> 5000 被占用时会自动换 5001/5002…；看黑色窗口打印的“打开：http://…”，不要死记 5000。
> 如果 5000 上已经有别的程序，手动打开 5000 会看到别人的页面，这是正常的。

### 2）采集台（独立）

```powershell
cd ..\01-采集程序
.\启动采集台.bat
# http://127.0.0.1:5100
```

### 3）导入闭环

1. 采集台 → 导出 / 导入 → 生成数据包；
2. 网页右上角“数据导入” → 上传 zip，填 `IMPORT_TOKEN`；
3. 导入成功后点“刷新首页”：词条数增加，搜索能搜到，新词条按主题挂到地图点；
4. 采集台也可以用“导入到网站”直接 POST 到 `http://127.0.0.1:5000`。

### 4）部署到腾讯云

见 [deploy/README.md](deploy/README.md)。核心：本地 `pnpm build`，上传 `backend/` + `data/ui/` + `data/media/` + `frontend/dist/` + `deploy/`；Nginx 静态 + 反代 `/api/`；systemd 守护后端。

### 5）数据校对 / 3D 展厅 / 小游戏

- `/curate`：填 `REVIEW_TOKEN` + 校对人和备注，把词条/关系改成 `已核对 / 待核对 / 存疑`；词条页状态旁有“去校对”。
- `/exhibition`：CSS 3D 书画展厅，自动/手动旋转；只展示有图像证据的展品。
- `/games`：飞花令、曲水流觞排序、人物猜谜，本地数据、不联网。
- 人工数据（docx 的 10 张图/12 条新词条）接入说明见 [docs/07-人工数据接入.md](docs/07-人工数据接入.md)。
- 地名与经纬度、导入地图规则见 [docs/08-地名与经纬度.md](docs/08-地名与经纬度.md)。
- GitHub 托管步骤见 [docs/09-GitHub托管.md](docs/09-GitHub托管.md)。

---

## 目录

```
课题8-v2/
├── AGENTS.md                 ← 给 Codex 的总纲
├── docs/
│   ├── 00-总览与裁决.md       ← 先看这个
│   ├── 01-数据契约-v2.md
│   ├── 02-接口契约-v2.md
│   ├── 03-采集程序.md
│   ├── 04-后端与导入.md
│   ├── 05-前端-文脉山河.md
│   └── 06-部署与验收.md
├── data/
│   ├── data-3topics.v2.json  ← 唯一 legacy 数据源（141 条）
│   └── ui/                   ← 网页实际读取的数据（可被导入扩充）
├── tools/build_ui_data.py    ← legacy → UI 数据
├── frontend/                 ← 文脉山河（React）；dist 已构建
├── backend/                  ← 生产后端（stdlib HTTP + JSON）
├── deploy/                   ← Nginx + systemd / 腾讯云 2C2G
├── 启动网页.bat              ← Windows 本地一键启动
└── archive/                  ← 旧文档说明
```

---

## 三条红线

1. **不编来源**：URL、页码、书名对不上，就降 `存疑` 或删。
2. **机器不算“已核对”**：置信度高只是“少看几眼”；只有人在复核页点“通过”并签字才 `已核对`。
3. **不删存疑**：存疑只能降级/补证，不许为了比例物理删除。

---

## 当前最大缺口

- **0 条已核对**。网页现在 84 词条 + 75 关系 = 159 条（含人工 docx 的 12 词条/6 关系）；原 141 条的 60% = 85 条，按 159 条算 60% = 96 条。
- 先核“演示路径”10–15 条（兰亭集序、王羲之、兰亭雅集、神龙本、定武本等）；
- 如果老师明确要求 60%，再按 85 条排期；不要先把自己逼死。
- 网页导入/后端/部署已落地；剩余是“补数据核对”和“图算法/纠错审核”等 P1，不是建站。

---

## 旧东西去哪了

- 旧文档包：`../课题8-文化主题关联地图-文档包-v1.0/`（保留，不再作为实现依据）。
- 旧采集工具：`../爬取数据程序与提示词/handoff/tools/`（保留作 CLI，已修 3 个 bug）。
- 旧前端（ECharts）与旧 `test.md`：作废；见 `docs/00-总览与裁决.md`。
- 旧 `文脉山河-前端UI提示词.md`：**只读设计依据**，不要改它的视觉方向。

---

## 常见问题

**Q：前端打不开？**
先确认后端 `python backend/server.py` 在 5000；或 `pnpm dev` 在 5173（已配 `/api` 代理）。生产由 Nginx 发 `dist/`。

**Q：地图是空白/怪形？**
`china.geo.json` 来自 DataV 演示底图；`ChinaMap` 会自动修正环方向。上线前换标准地图。

**Q：采集台抓不到？**
很多站点有反爬/登录/JS；用“手动粘贴”兜底。维基文库 API 在 robots 里是禁止的，默认 `CRAWLER_RESPECT_ROBOTS=0`；要严格遵守设 `1`。

**Q：采集台导入失败？**
网页 `/admin` 填的 token 要和后端 `IMPORT_TOKEN` 一致；zip 必须是采集台“生成数据包”的产物。

**Q：导入后网页没变化？**
导入成功后要点“刷新首页”；前端从 `/api/ui/bootstrap` 重新取全量数据。若仍不变，看 `/api/stats` 和浏览器控制台。

**Q：为什么搜索“兰亭”只有 28 条？**
兰亭主题 30 个节点；全库 84 词条（含人工 docx 的会稽/端砚/墨等）。搜索页右上角会显示命中数。
