# 网页成品交付说明（2026-10-19）

> 位置：`课题V3/源码/网站/`（源码）；可运行成品在 `课题V3/成品/网页-Windows/`
> 本目录已经是可本地运行、可部署到腾讯云 2C2G 的网页成品，不再需要 Codex 生成 Flask 后端。

---

## 1. 本地启动

双击 `启动网页.bat`（内置 `backend/server-dist/` Windows exe，**不需要装 Python**）：

- 默认 5000；被占用会自动换 **5001/5002…**，黑色窗口会打印实际地址；
- 浏览器自动打开实际地址；
- 如果 5000 上有别的程序，手动打开 5000 会看到别人的页面，认准窗口里的 URL；
- 整个目录太大时，可直接解压 `wenmai-web-local-Windows.zip`（exe + data + dist + bat），不用 Python。

也可以源码方式：

```powershell
cd 课题V3\源码\网站\backend
$env:IMPORT_TOKEN="test-token"
python server.py
```

打开：

- 首页：<http://127.0.0.1:5000/>（或实际端口）
- 数据导入：`/admin`
- 数据校对：`/curate`
- 3D 展厅：`/exhibition`
- 小游戏：`/games`

`frontend/dist` 已构建；只有改前端源码才需要 `pnpm install && pnpm build`。

---

## 2. 导入采集台数据

1. 采集台导出 zip；
2. 网页右上角“数据导入”；
3. 填 `IMPORT_TOKEN`（本地默认 `test-token`，生产必须改）；
4. 上传 zip → 导入完成 → 点“刷新首页”。

导入后：

- `/api/ui/bootstrap` 返回新 entries/places/relations；
- 首页词条数、搜索、地图挂靠点计数更新；
- 新数据默认 **待核对**（即使采集台里人工通过，导入也先降为待核对，避免误把机器/导出当签字）；
- 新主题若在 `backend/server.py` 的 `TOPIC_COORDS`（兰亭/黄州/庐山/会稽）或包内 `topics[].lon/lat` 有坐标，会新增地图点；未知主题只进搜索/关系，不硬造坐标。

---

## 3. 部署

**已上线（共享小组服务器，直接用端口）：** <http://<YOUR_SERVER_IP>:5008/>
目录 `/home/<SERVER_USER>/wenmai`；启停 `start.sh` / `stop.sh`；`@reboot` 自动启动。详见 `../服务器部署记录.md`。

独立服务器仍可按 `deploy/README.md`：

- Nginx 静态 + 反代 `/api/`、`/media/`；
- systemd 守护 `backend/server.py`（127.0.0.1:5000）；
- 2C2G 够用；前端静态不占 Python 内存；
- 上传包 `wenmai-web-2C2G.zip`（backend + data/ui + data/media + frontend/dist + deploy）。

> 共享服务器这次**没有动 Nginx/systemd**，避免影响其他同学；用独立端口 5008 + `nohup` 运行。

---

## 4. 已测试

- 首页/搜索/词条/关系图/小地图（API 取数）；地图滚轮缩放、拖动、双击还原已测；
- 后端 bootstrap 初始 **84/11/75/4**（141 legacy + 人工 docx 增量）；
- 人工 docx 的 10 张图已抽出，`/media/human/...` 可访问；**10 张图全部授权通过**（`license` 已改，`data/media/authorizations.json` 审计）；
- 导入采集台 zip：72→74 词条（干净基础库）或 84→更多；搜索新词条命中；
- 新主题“苏州”包内**不带坐标**也能导入：`backend/geo.py` 地名库补 120.62,31.30，places +1；
- `/curate` 状态接口：已核对↔待核对可写，写 `data/reviews.json`；
- `/games` 已升级为 6 种：飞花令、配对、年表、排序、猜谜、地图定位；倒计时/连击/本地最佳；
- `/api/geo/geocode?name=苏州` 返回本地库结果；未知地名返回 `found:false`，不硬造；
- `/admin` 上传 UI（浏览器内）返回“导入完成”；
- 静态 fallback（后端不在时）仍显示打包数据；
- `frontend` TypeScript + Vite `pnpm build` 通过；
- `启动网页.bat` 在 5000 被占用时自动落到 5001；不再依赖 `python` 命令；
- 部署 zip 解压后 `/api/health`、`/api/ui/bootstrap`、`/admin` 正常。

---

## 5. 与之前方案的偏离（需要你知道）

1. **没有用 Flask + SQLite**：改成 Python 标准库 `http.server` + JSON 数据。原因：2C2G 部署更简单、无 pip 依赖、当前数据量小；接口形状不变。若数据到几万条再换 SQLite。
2. **后端仍是单进程**：Nginx 反代 + systemd；2C2G 足够；没有 gunicorn 多 worker。
3. **未实现完整 16 个 legacy 接口/图算法/纠错审核**：保留常用 legacy、UI 7、bootstrap、package 导入；`auto_fetch` 仍由采集台负责。
4. **导入默认全部待核对**：不把采集台的 `review.json` 自动写成“已核对”；如要保留人工通过状态，需要另加策略。
5. **`/admin`、`/curate` 没有登录**：分别靠 `IMPORT_TOKEN`、`REVIEW_TOKEN` 保护；知道口令的人都能导入/改状态，生产要换长口令，必要时加 IP 白名单/HTTP Basic。
6. **地图底图仍是 DataV 演示 GeoJSON**：上线前换标准地图并标注审图号。
7. **共享服务器用 5008 端口直连，没有 Nginx/systemd**：避免影响其他同学；独立服务器按 `deploy/README.md` 走 Nginx+systemd。当前是 HTTP，没有域名/HTTPS。
8. **人工数据状态**：docx 新增 12 词条/6 关系全部 `待核对`；图片授权通过不等于词条内容“已核对”。
9. **图片授权**：10 张人工图已获提供者确认，可用于本课程网站/课堂展示；转载/商用另议。
10. **地名库不是全国全量**：默认只查 30 多个常用文化地点；未知地名需补 `data/geo/gazetteer.json`，或显式 `GEOCODER=nominatim` 联网（结果需复核）。

---

## 6. 目录

```
02-统一产物-V2/
├── 启动网页.bat
├── wenmai-web-2C2G.zip     ← 服务器上传包
├── backend/server.py       ← 生产后端（零依赖）
├── backend/server-dist/    ← Windows 本地 exe（bat 用）
├── frontend/dist/          ← 已构建网页
├── frontend/src/           ← React 源码
├── data/ui/                ← 84/11/75/4，导入/校对会写这里
├── data/media/human/       ← 人工 docx 抽出的 10 张图（已授权）
├── data/geo/               ← 地名库（本地经纬度）
├── deploy/                 ← Nginx + systemd + 腾讯云步骤
└── docs/screenshots/       ← 首页/导入页/导入后截图
```
