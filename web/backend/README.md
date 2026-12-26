# backend · 文脉山河后端（生产可用，零依赖）

> 单进程 Python 标准库 HTTP 服务；给前端提供 `/api/ui/*`，接收采集台 zip 导入，直接托管 `frontend/dist`。
> 2C2G 小服务器够用；不需要 Flask / gunicorn / Node。

## 本地启动

```powershell
cd 课题V3\源码\网站\backend
$env:IMPORT_TOKEN="test-token"
python server.py
```

打开 `http://127.0.0.1:5000/`；导入页 `http://127.0.0.1:5000/admin`。

或双击上一级目录的 `启动网页.bat`（默认 token `test-token`）。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `BACKEND_HOST` | `127.0.0.1` | 生产不要改 `0.0.0.0`，由 Nginx 反代 |
| `BACKEND_PORT` | `5000` | |
| `IMPORT_TOKEN` | `change-me-before-deploy` | **必须改**；导入页/采集台共用 |
| `REVIEW_TOKEN` | 同 `IMPORT_TOKEN` | `/curate` 改状态用；生产建议单独设 |
| `OPEN_BROWSER` | `1` | 本地启动时自动开浏览器；`0` 关闭 |
| `WENMAI_DATA` | `../data` | 数据目录，存 `ui/*.json` 与 `media/` |
| `WENMAI_DIST` | `../frontend/dist` | 前端构建产物 |
| `WENMAI_SYNC_FE` | `1` | 是否同步回 `frontend/src/data`（生产建议 `0`） |
| `MAX_UPLOAD_MB` | `50` | 导入 zip 上限 |
| `CORS_ORIGIN` | 空 | 只有前后端不同源时才设，如 `https://example.com` |
| `GEOCODER` | `local` | `local` 只查本地地名库；`nominatim` 才联网查未知地名（慢、需复核） |

## 已实现

- `GET /api/ui/bootstrap`：一次返回 entries/places/relations/topics/facets；
- `GET /api/ui/facets|topics|search|entries/<id>|map/points|graph/<id>|places/<id>/entries`；
- `POST /api/import/package`：zip、`X-Import-Token`、ID 重映射、去重、默认待核对、media 复制、facets 重算、地图挂靠；
- `POST /api/ui/entries/<id>/status`、`POST /api/ui/relations/<id>/status`：`X-Review-Token` 改 `已核对/待核对/存疑`，写 `data/reviews.json`；
- `GET /api/geo/geocode?name=苏州`：本地地名库查询；新增主题/地点导入时自动用它补经纬度（`data/geo/gazetteer.json`）；
- legacy 常用：`/api/health`、`/api/stats`、`/api/topics`、`/api/graph`、`/api/evidence/<id>`、`/api/nodes`、`/api/edges`、`/api/corrections`（GET/POST）、`/api/analyze`；
- 静态服务 `frontend/dist`、`/media/`（含 `data/media/human/`）、`/admin`、`/curate`（React Router fallback）。
## 导入后发生什么

1. `n9xxx/e9xxx` 重映射到下一个 4 位 ID；
2. 同主题同名复用，不重复造词条；
3. 新词条按主题挂到已有地图点（如兰亭 → 绍兴兰亭），`count/topic_count` 增加；
4. 新主题若在内置坐标表（兰亭/黄州/庐山/会稽）会自动建地图点；
5. 新数据一律 `待核对`；只有采集台 `review.json` 里人工 approved 的才可 `已核对`；
6. 写 `data/ui/*.json` 与 `media/`；原子替换，单进程锁。

## 未实现/简化

- `auto_fetch` 返回 `FETCH_FAILED`（抓取请用采集台）；
- `candidates` / `fetch_candidates` 返回空；
- `corrections/<id>/review` 未实现；
- 图算法只做 degree；社区/桥边/最短路径未做；
- 元数据存 JSON，未上 SQLite（数据量到几万再换，接口不变）。

## 测试

```bash
curl -s http://127.0.0.1:5000/api/health
curl -s "http://127.0.0.1:5000/api/ui/search?q=兰亭"
curl -s http://127.0.0.1:5000/api/ui/bootstrap | head -c 200
```

导入：

```bash
curl -s -X POST http://127.0.0.1:5000/api/import/package \
  -H "Content-Type: application/zip" \
  -H "X-Import-Token: test-token" \
  --data-binary @package.zip
```

## 部署

见 `../deploy/README.md`（腾讯云 2C2G / Nginx / systemd）。
