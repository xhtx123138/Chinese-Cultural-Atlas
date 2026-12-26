# 部署与验收 v2

> **V3 已落地**：实际部署文件在 `deploy/`（Nginx + systemd + 2C2G）；后端是 `backend/server.py`（标准库），不是 Flask/venv。
> 以 `deploy/README.md` 为准；下文是验收/历史参考。

> 服务器沿用旧 `deploy.md` 的腾讯轻量 + Ubuntu 22.04 + Nginx + venv 方案；
> v2 的变化：前端变成 **React 构建后的 `frontend/dist` 静态目录**；采集台只在本地跑，不上服务器。

---

## 1. 部署拓扑

```
浏览器
  │ 80
  ▼
Nginx ── /        → /var/www/culture-graph/frontend/dist
  └──── /api/    → 127.0.0.1:5000 (Flask)
                     └── SQLite culture_graph.db
本地（不部署）
  采集台 127.0.0.1:5100 → 导出 zip → POST /api/import/package
```

- 5000 端口**绝对不放公网**；只让 Nginx 反代。
- 采集台不放在服务器上；它需要读本地文件/图片，放在组员电脑。
- 前端 `dist` 里没有密钥；`VITE_API_BASE` 只在构建时用，默认相对 `/api`。

---

## 2. 构建前端

```powershell
cd 课题8-v2\frontend
pnpm install
pnpm build
# 产物：frontend\dist\
```

本地预览：

```powershell
pnpm preview
```

> 构建时如需固定 API 根：

```powershell
$env:VITE_API_BASE="http://127.0.0.1:5000/api"
pnpm build
```

---

## 3. Nginx 配置（在旧配置上改 root）

```nginx
server {
    listen 80;
    server_name _;
    root /var/www/culture-graph/frontend/dist;   # 改这里
    index index.html;
    charset utf-8;
    client_max_body_size 25m;                    # package zip 最大 20MB

    location /api/ {
        proxy_pass http://127.0.0.1:5000;        # 结尾不能加 /
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_connect_timeout 5s;
        proxy_read_timeout 120s;                 # 导入 zip 可能慢
    }

    location / {
        try_files $uri $uri/ /index.html;        # React Router 刷新不 404
    }

    location ~* \.(db|db-wal|db-shm|py|sql|env|log|out|bak)$ { deny all; }
}
```

改完：

```bash
sudo nginx -t && sudo systemctl reload nginx
```

> React 是单页应用，必须 `try_files ... /index.html`；否则刷新 `/entry/n0002` 会 404。这是 v2 和旧静态页最大的部署差异。

---

## 4. 后端启动

### 4.1 演示后端（零依赖，先跑通用）

```bash
cd 课题8-v2/backend
set IMPORT_TOKEN=test-token          # Windows PowerShell: $env:IMPORT_TOKEN="test-token"
python server.py
```

- 默认 `127.0.0.1:5000`；`/api/ui/*` + `POST /api/import/package` + 常用 legacy；
- 若 `frontend/dist` 已构建，打开 `http://127.0.0.1:5000/` 就是前端；
- 这是演示后端，正式 16 接口/图算法按 `docs/04` 用 Flask 生成。

### 4.2 正式 Flask（按 docs/04 生成后）

```bash
cd /var/www/culture-graph/backend
source .venv/bin/activate
set -a; source .env; set +a
python3 -m database --init
python3 import_data.py --file data.json
nohup python3 app.py > logs/run.out 2>&1 &
```

`.env`：

```ini
IMPORT_TOKEN=<随机串，不许用 change-me-before-deploy>
DEEPSEEK_API_KEY=
LLM_ENABLED=0
DB_PATH=./culture_graph.db
```

---

## 5. 验收清单（v2，替代旧 test.md）

### 5.1 前端（静态数据也能过）

- [ ] `pnpm build` 无 TS 错误；`dist/index.html` 存在。
- [ ] 首页 1440×900 不横向滚动；地图完整；四个筛选可用。
- [ ] 搜索“兰亭” → 28 条；点“兰亭集序” → `/entry/n0002`。
- [ ] 词条页：标题/朝代/别名/摘要/时间轴/作品/关联/关系图/小地图/出处都出现。
- [ ] 关系图 ego/全景切换；点邻居能跳转。
- [ ] 搜索“不存在” → 空态 + 推荐，不白屏。
- [ ] 手机 375×667：单栏、地图 55vh、无横向滚动。

### 5.2 数据与接口

- [ ] `/api/stats`：`records=141`（72+69），`verified=0`，`verified_ratio=0.0`。
- [ ] `/api/ui/search?q=兰亭`：`total=28`。
- [ ] `/api/ui/entries/n0002`：有 `relations/places/sources`。
- [ ] `/api/ui/map/points`：10 个点。
- [ ] `/api/ui/graph/n0002?mode=ego`：中心 + 邻居。
- [ ] legacy `/api/graph?topic=兰亭`：nodes/edges 非空，无悬空边。
- [ ] `/api/evidence/e0003`：有 evidence（若该边有引文）；空时 `tag=暂无依据`。
- [ ] 导入 zip：返回 `code:0`，`records` 增加；新记录 `status=待核对`。

### 5.3 采集台

- [ ] `python app.py` 打开 `127.0.0.1:5100`，无报错。
- [ ] 维基文库关键词“兰亭集序”能抓到正文 + 候选 + 图片。
- [ ] 手动粘贴能生成候选。
- [ ] `<0.60` 的候选必须人工；人工通过后 `data_status=已核对`。
- [ ] 导出 zip，`data.json` 无自环、`source != target`；`manifest` 计数正确。
- [ ] 导入网站成功；失败时能看到错误信息。

### 5.4 安全

- [ ] `app.run(host="127.0.0.1")`；`ss -lntp | grep 5000` 不是 `0.0.0.0`。
- [ ] `.env` 不在 git；`git status` 没有 `.env/logs/*.db/media/exports`。
- [ ] `IMPORT_TOKEN` 已改；`DEEPSEEK_API_KEY` 只从环境变量读。
- [ ] 错误响应不含 traceback/绝对路径/密钥。

---

## 6. 现场演示脚本（按真实数据改）

> 旧脚本说“42 节点 / 61 边 / 67%”，**全部作废**。v2 真实：兰亭 28 节点 / 28 边，141 条总记录，0 已核对。

| 步 | 操作 | 说一句 | 预期 |
|---|---|---|---|
| 1 | 打开首页 | “这是文脉山河，右侧是当前筛选与地点索引” | 地图 10 点、72 词条 |
| 2 | 输入“兰亭” | “检索兰亭，右图只显示命中的地点” | 28 条、1 个地点 |
| 3 | 点“兰亭集序” | “词条页把生平行迹、作品、关系、出处放在一页” | 标题/时间轴/关系图/小地图 |
| 4 | 点关系图邻居 | “关系图可以 ego/全景切换，点节点跳转” | 跳到王羲之/兰亭雅集 |
| 5 | 点“纠错 / 反馈” | “允许纠错，但必须写理由、待审核” | 弹窗；提交后提示待审核 |
| 6 | 打开采集台，抓一条 | “抓来的东西不直接入库，先清洗、评分、人工复核” | 候选 + 置信度 |
| 7 | 复核通过一条，导出 zip | “只导出通过/机器通过的；包里有 manifest/review/media” | zip 生成 |
| 8 | 导入网站 | “POST /api/import/package，导入后默认待核对” | `code:0`，计数增加 |

> 第 4 步不要承诺“绿色依据充分”：当前 17 条边有引文、每条 1 条证据、0 条 `verified=1`，`tag` 只会是“单一依据”或“暂无依据”。要演示绿色，先给一条边补第 2 条证据并人工通过。

---

## 7. 已知缺口（答辩前必须说清）

1. **0 条已核对**：真实性维度还没有硬证据；先核 10–15 条演示路径，或按老师要求核 85 条（141×60%）。
2. **后端未生成**：前端静态数据可看；legacy 16 + UI 7 + package 导入需要按 `04` 生成。
3. **桥边太多**：兰亭 21/27 是桥；不要全高亮，改成“前 N 条/占比”。
4. **地图底图**：DataV 演示底图，未审图；上线前换标准地图。
5. **图片版权**：采集台默认 `license=待确认`；导出前人工补。
6. **字体**：隶书/行楷依赖系统字体；不能打包 `.ttf`。

---

## 8. 一句话

**先把 `frontend/dist` 和 `backend` 跑起来，再把 141 条导进去；不要再用旧 test.md 的 192/67% 数字。**
