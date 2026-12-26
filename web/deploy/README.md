# 文脉山河 · 部署说明（腾讯云 2 核 2G 轻量应用服务器）

> 目标：把本地网页放到 Linux 小服务器上，公网能访问；采集台仍在本机跑，导出 zip 后在网页 `/admin` 导入。
> 适用：Ubuntu 22.04 / Debian 12（腾讯云轻量默认镜像）；2C2G 足够。
> 后端是零依赖 Python 标准库，**不需要 Flask / gunicorn / Node**。

---

## 1. 本地先构建

在 Windows 本地：

```powershell
cd 课题V3\源码\网站\frontend
pnpm install
pnpm build
```

产物：`frontend/dist/`。

需要上传到服务器的文件：

```
backend/server.py
backend/README.md（可选）
data/ui/*.json              ← 初始 141 条；也可以只传空目录让导入生成
frontend/dist/              ← 整个目录
deploy/nginx.conf
deploy/wenmai.service
```

`data/data-3topics.v2.json` 是 legacy 源，不必上传；网页只用 `data/ui/*.json`。

---

## 2. 服务器目录

```bash
sudo useradd --system --create-home --shell /usr/sbin/nologin wenmai || true
sudo mkdir -p /opt/wenmai/{backend,data/ui,frontend/dist,media}
sudo chown -R wenmai:<REDACTED_PASSWORD> /opt/wenmai
```

上传后应得到：

```
/opt/wenmai/
├── backend/server.py
├── data/ui/{entries,places,relations,topics,facets}.json
├── frontend/dist/index.html
└── media/                 ← 导入包里的图片会放这里
```

---

## 3. 配置口令

推荐把口令放 `/etc/wenmai.env`：

```bash
sudo tee /etc/wenmai.env >/dev/null <<'EOF'
IMPORT_TOKEN=换成你自己的长口令
REVIEW_TOKEN=换成另一个长口令
EOF
sudo chmod 600 /etc/wenmai.env
```

然后在 `wenmai.service` 里用：

```ini
EnvironmentFile=/etc/wenmai.env
```

也可以直接改 service 里的 `Environment=IMPORT_TOKEN=...`。

> 默认口令 `change-me-before-deploy` 必须改；否则任何人都能导入。

---

## 4. systemd

```bash
sudo cp deploy/wenmai.service /etc/systemd/system/wenmai.service
sudo nano /etc/systemd/system/wenmai.service   # 改 IMPORT_TOKEN
sudo systemctl daemon-reload
sudo systemctl enable --now wenmai
sudo systemctl status wenmai --no-pager
```

日志：

```bash
sudo journalctl -u wenmai -f
```

本机自测：

```bash
curl http://127.0.0.1:5000/api/health
curl "http://127.0.0.1:5000/api/ui/bootstrap" | head -c 200
```

---

## 5. Nginx

```bash
sudo apt update && sudo apt install -y nginx
sudo cp deploy/nginx.conf /etc/nginx/sites-available/wenmai
sudo ln -sf /etc/nginx/sites-available/wenmai /etc/nginx/sites-enabled/wenmai
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

浏览器打开 `http://服务器公网IP/`：

- 首页/搜索/词条正常；
- 右上角“数据导入”进入 `/admin`；
- 导入采集台 zip，填 `IMPORT_TOKEN`；
- 导入完成后点“刷新首页”，词条数、搜索、地图挂靠点会更新。

### 腾讯云安全组

轻量应用服务器控制台 → 防火墙 → 放行：

- `80/tcp`（HTTP）
- `443/tcp`（HTTPS，可选）

**不要**放行 5000；后端只监听 `127.0.0.1`。

---

## 6. HTTPS（可选）

有域名时：

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your.domain.com
```

没有域名可先用 IP + HTTP；答辩演示够用。

---

## 7. 导入数据会写哪里

| 内容 | 路径 |
|---|---|
| 词条/地点/关系 | `/opt/wenmai/data/ui/*.json` |
| 图片 | `/opt/wenmai/media/` |
| 导入素材 zip | 不落盘（内存解析，上限 50MB） |

备份：

```bash
sudo tar czf /root/wenmai-data-$(date +%F).tgz /opt/wenmai/data /opt/wenmai/media
```

恢复：解压覆盖后 `sudo systemctl restart wenmai`。

---

## 8. 2C2G 注意事项

- 前端是纯静态，Nginx 直接发，不占 Python 内存；
- 后端单进程 + 线程，141→几百条 JSON 足够；
- `client_max_body_size 50m` 与 `MAX_UPLOAD_MB=50` 对齐；
- 不要在这台机器上跑 `pnpm dev` / 构建；本地构建后只传 `dist/`；
- 若以后数据到几万条，再换 SQLite/PostgreSQL，接口不变。

---

## 9. 更新版本

```bash
# 本地重新 pnpm build
scp -r frontend/dist/* root@服务器:/opt/wenmai/frontend/dist/
scp backend/server.py root@服务器:/opt/wenmai/backend/server.py
ssh root@服务器 'chown -R wenmai:<REDACTED_PASSWORD> /opt/wenmai && systemctl restart wenmai'
```

---

## 10. 常见问题

| 现象 | 处理 |
|---|---|
| 首页 502 | `systemctl status wenmai`；看 `journalctl -u wenmai -n 50` |
| `/admin` 刷新 404 | Nginx 缺 `try_files ... /index.html` |
| 导入 401/400 | token 不一致；或 zip 不是采集台导出的 |
| 导入后首页没变 | 刷新首页；浏览器缓存；看 `/api/ui/bootstrap` 的 entries 数 |
| 地图没新点 | 新主题未内置坐标；现有 3 主题会挂到已有地点，计数增加 |
| 图片不显示 | Nginx `/media/` 反代；`/opt/wenmai/media` 权限 |
