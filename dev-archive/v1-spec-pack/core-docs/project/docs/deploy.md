# 部署文档（docs/deploy.md）

> **v1 历史存档（2026-10-19）**：服务器/venv/备份步骤仍可参考；但 v2 前端是 React 构建后的 `frontend/dist`，Nginx root 与 `try_files` 有变化。
> 新部署以 `课题8-v2/docs/06-部署与验收.md` 为准。

> 课题 8　文化主题关联地图　·　目标等级：**挑战层（优秀线）**　·　版本 v1.0（2026-10-17）　·　负责人：部署（1 人）
> 依据：`docs/backend.md` 第 2 / 10 / 11 / 12 章、`docs/INTERFACE_CONTRACT.md` 第 1 章；`deploy/nginx.conf` 抄第 7 章
> 全文 `<...>` 都要换成自己的值；每个代码块第一行注释标了在哪台机器敲，**看错机器是新手第一大坑**。

## 1. 你要什么（买之前对一遍）

**三条铁律**：80 放行 / **5000 绝对不放行**；Flask 只绑 `127.0.0.1:5000`，公网只从 80 进、`/api/` 由 Nginx 转发；前端接口地址一律写 `/api/...` 相对路径，**不许写 IP**（换域名、换环境就白屏）。
**依赖只有四个**：`Flask==3.0.3`、`flask-cors==4.0.1`、`requests==2.32.3`、`networkx==3.3`。多了就是错。
**5000 为什么不能放**：放了等于绕过 Nginx 直接暴露写接口（`POST /api/import` 能一键重置全库），而 `flask-cors` 开的是 `origins:"*"`，公网谁都能改你的数据。

| 项 | 要求 | 说明 |
|---|---|---|
| 服务器 | 腾讯云**轻量应用服务器**（别买 CVM） | 学生认证有优惠 |
| 系统 | **Ubuntu Server 22.04 LTS 64bit** | 24.04 的包名/命令有差异，网上教程对不上 |
| 配置 | 2 核 2G / 40G 盘 / 3Mbps | 本项目峰值内存约 200MB；**别装 torch**，2G 直接 OOM |
| 域名 | **不需要**，`http://<公网IP>/` 就能演示 | 想上 HTTPS 才买（第 11.3 节） |

| 端口 | 用途 | 放行？ |
|---|---|---|
| 22 | SSH 登录 | 放行（最好只放自己家 IP） |
| 80 | Nginx 入口，网页和接口都走它 | **放行** |
| 5000 | Flask 内部端口 | **绝对不放行** |

## 2. 一次性准备（腾讯云控制台点鼠标）

1. 控制台 → 搜「轻量应用服务器」→ 进实例列表。
2. 「更多」→「重装系统」→ **Ubuntu Server 22.04 LTS 64bit** → 设密码（抄纸上）。
3. 实例详情 →「防火墙」→ 添加 `HTTP(80)` 来源 `0.0.0.0/0`；`SSH(22)` 放行；**不要加 5000**。
4. 抄下「公网 IP」，形如 `123.45.67.89`，下文记作 `<公网IP>`。
5. 第一次登录（腾讯云 Ubuntu 镜像默认用户是 `ubuntu`，不是 root），登录后先做几个检查：

```powershell
# 【你的 Windows 电脑 · PowerShell】
ssh ubuntu@<公网IP>      # 连不上再试 ssh root@<公网IP>（有人重装时只设了 root 密码）
```

```bash
# 【服务器】登录成功后
lsb_release -a      # 期望 Ubuntu 22.04.x LTS
free -h             # 期望 Mem 约 1.9Gi；df -h / 期望 Avail 大于 10G
sudo ufw status     # 期望 inactive；若是 active，执行：sudo ufw allow 22/tcp && sudo ufw allow 80/tcp
```

## 3. 装环境（逐条敲）

```bash
# 【服务器】
sudo apt update        # 第一次可能慢 1-2 分钟

# 一次装齐；sqlite3 是第 5 章数条数和第 10 章备份要用的
sudo apt install -y python3 python3-pip python3-venv nginx sqlite3 curl

python3 --version      # 期望 Python 3.10.x；nginx -v 期望 nginx/1.18.0 (Ubuntu)
```

**为什么必须用 venv**：系统自带的 `python3` 归 apt 管，直接 `pip3 install` 会把包装进 `/usr/lib/python3`，污染系统 Python，严重时连 `apt install` 都报错、只能重装系统。`venv` 是项目专属的小房间：装坏了 `rm -rf .venv` 重来，系统毫发无伤；六个人装同一份 `requirements.txt`，版本也一致，不会"我这儿能跑你那儿不能跑"。

```bash
# 【服务器】一段到底：建目录 → venv → 四个依赖 → 环境变量（$USER 就是 ubuntu，之后基本不用 sudo）
sudo mkdir -p /var/www/culture-graph && sudo chown -R $USER:$USER /var/www/culture-graph
mkdir -p /var/www/culture-graph/backend
cd /var/www/culture-graph/backend

python3 -m venv .venv
source .venv/bin/activate       # 每次 ssh 登录后都要重跑；行首出现 (.venv) 才算成功
which python3                   # 期望 /var/www/culture-graph/backend/.venv/bin/python3

# 四个依赖（heredoc 写法，不用会 vim）
cat > requirements.txt << 'EOF'
Flask==3.0.3
flask-cors==4.0.1
requests==2.32.3
networkx==3.3
EOF

pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple   # 以后不用再带 -i
pip list | grep -iE "Flask|flask-cors|requests|networkx"                   # 四行都在才算成功

# 环境变量：IMPORT_TOKEN 必须设；DEEPSEEK_API_KEY 可选（不填自动降级，照常返回 code:0）
python3 -c "import secrets; print(secrets.token_hex(16))"                  # 生成口令，抄下来

cat > .env << 'EOF'
# 大模型（可选）
DEEPSEEK_API_KEY=
LLM_ENABLED=0
LLM_MODEL=deepseek-chat
LLM_DAILY_LIMIT=20

# 导入口令（公网必需，填上一步那串随机字符；不许留 change-me-before-deploy）
IMPORT_TOKEN=<你的口令>

# 运行参数
DB_PATH=./culture_graph.db
LOG_LEVEL=INFO
MIN_SCORE=0.30
EOF

chmod 600 .env && cat .env       # 本项目不装 python-dotenv（依赖只有四个），变量靠第 6 章的 set -a; source .env; set +a 导进 shell
```

## 4. 上传项目（Windows 用 scp）

服务器目录规划先记死——**第 7 章 Nginx 的 `root` 就指 `frontend/`**：

```
/var/www/culture-graph/
├── backend/     # app.py database.py ... data.json requirements.txt .env；.venv/ 数据库 logs/ 都在这里生成
├── frontend/    # index.html style.css graph.js panel.js   ← Nginx root
├── deploy/      # nginx.conf deploy.sh（存档，不参与运行）
└── backup/      # 第 10 章的数据库备份
```

```powershell
# 【你的 Windows 电脑 · PowerShell】方案一：scp（推荐，最直观；下面两个方案选一个，别都做）
dir "C:\Users\xiaoc\Desktop\project\backend"    # 先确认本地路径存在，xiaoc 换成你的用户名

scp -r "C:\Users\xiaoc\Desktop\project\backend"  ubuntu@<公网IP>:/var/www/culture-graph/
scp -r "C:\Users\xiaoc\Desktop\project\frontend" ubuntu@<公网IP>:/var/www/culture-graph/
# 三条硬规矩：① 路径含中文或空格必须加双引号；② 传目录必须带 -r；③ 目标目录必须已存在（scp 不会建目录）
```

```bash
# 【服务器】方案二：git clone（有仓库才用），以及方案一、二都要做的验证与权限
sudo apt install -y git
git clone <你的仓库HTTPS地址> /tmp/project-src
cp -r /tmp/project-src/backend/.  /var/www/culture-graph/backend/
cp -r /tmp/project-src/frontend/. /var/www/culture-graph/frontend/
rm -rf /tmp/project-src

# 验证 + 统一权限（nginx 以 www-data 身份读文件，目录必须 755）
cd /var/www/culture-graph
ls -l backend/app.py frontend/index.html      # 两个文件都必须存在
sudo chown -R $USER:$USER /var/www/culture-graph
chmod -R 755 /var/www/culture-graph
```

## 5. 初始化数据（建库 → 校验 → 导入 → 数条数）

```bash
# 【服务器 · backend 目录，已激活 venv】
cd /var/www/culture-graph/backend
source .venv/bin/activate
mkdir -p logs

python3 -m database --init            # 建 6 张表 + 索引 + v_topic_stats 视图

# 确认 WAL：没开 WAL，读写会互锁，现场连点十几下就可能 database is locked
sqlite3 culture_graph.db "PRAGMA journal_mode;"   # 期望输出小写 wal（不是就重建库）
sqlite3 culture_graph.db ".tables"                # 期望 topics nodes edges evidence corrections fetch_candidates

# 先 dry-run 校验（一条错整批不落库），过了再正式导入（单事务）
python3 import_data.py --file data.json --dry-run
python3 import_data.py --file data.json

# 数条数：一条 SQL 看完四张表 + 已核对数
sqlite3 culture_graph.db "SELECT (SELECT COUNT(*) FROM topics) AS topics, (SELECT COUNT(*) FROM nodes) AS nodes, (SELECT COUNT(*) FROM edges) AS edges, (SELECT COUNT(*) FROM evidence) AS evidence, (SELECT COUNT(*) FROM nodes WHERE status='已核对')+(SELECT COUNT(*) FROM edges WHERE status='已核对') AS verified;"

# 挑战层合格线（backend.md 第 5 章 P1-3 写死）：records = nodes+edges > 100，且 verified/records > 0.60
# 后端起来之后（第 6 章）再敲这条更权威的，PPT 那一页就截它的图：
curl -s http://127.0.0.1:5000/api/stats | python3 -m json.tool --no-ensure-ascii
# 期望 total.records 与上面一致，target.count_ok / target.verified_ok 都是 true
```

> 中文显示成 `\u5170\u4ead` 是正常的 JSON 转义（`--no-ensure-ascii` 只是让人好读）；`data.json` 若超过 1MB，别走 `/api/import`（后端 `MAX_CONTENT_LENGTH` 是 1MB，会 413），用上面的命令行导入。

## 6. 启动后端（nohup）

**`app.py` 里必须是 `app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)`**；写 `0.0.0.0` 等于把 5000 挂到公网，第 1 章白讲。

```bash
# 【服务器 · 必须先进 backend 目录】logs/ 和 ./culture_graph.db 都是相对路径，目录错了全跑偏
cd /var/www/culture-graph/backend
source .venv/bin/activate          # 必须有 (.venv)
mkdir -p logs

set -a; source .env; set +a        # 把 IMPORT_TOKEN 等导进 shell，nohup 会继承
echo $IMPORT_TOKEN                 # 有输出才继续

# 启动（整份文档唯一的启动命令，与 backend.md 第 11 章逐字一致）
nohup python3 app.py > logs/run.out 2>&1 &

sleep 2
ps -ef | grep -v grep | grep app.py       # 期望一条 python3 app.py

# 自测（排查顺序永远从这条开始）
grep -n "app.run" app.py                  # 期望输出里有 127.0.0.1
sudo ss -lntp | grep 5000                 # 期望 127.0.0.1:5000，不是 0.0.0.0:5000
curl -s http://127.0.0.1:5000/api/health  # 期望 {"code":0,...,"db":"ok","counts":{...},"llm":"off"}

tail -n 50 logs/run.out      # 启动报错（traceback）在这里
tail -n 50 logs/app.log      # 访问记录、慢请求、ERROR 在这里
# tail -f logs/run.out 可实时看；Ctrl+C 只退出 tail，不会关后端

# 停 / 重启
pkill -f app.py && sleep 1
ps -ef | grep -v grep | grep app.py       # 无输出 = 停干净；重启 = 再跑上面 cd / source / nohup 三行
```

## 7. Nginx 配置（整段复制，不用会 vim）

用 `sudo tee` 写文件（`sudo cat >` 不行：重定向是当前 shell 干的，会 Permission denied）：

```bash
# 【服务器】整段复制，一次执行
sudo tee /etc/nginx/sites-available/culture-graph > /dev/null << 'EOF'
server {
    listen 80;
    listen [::]:80;
    server_name _;                              # 没域名写 _；有域名改成 your.domain.com
    root  /var/www/culture-graph/frontend;      # 必须与第 4 章目录规划一致
    index index.html;
    charset utf-8;
    client_max_body_size 2m;                    # 给 data.json 留余量（后端自己还有 1MB 上限）
    gzip on;
    gzip_comp_level 5;
    gzip_types text/plain text/css application/javascript application/json image/svg+xml;
    access_log /var/log/nginx/culture-graph.access.log;
    error_log  /var/log/nginx/culture-graph.error.log warn;

    # ① 接口：/api/ 反代到 Flask
    #    proxy_pass 结尾【绝对不能加斜杠】，否则 /api/topics 会被改写成 /topics → 404
    location /api/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 5s;
        proxy_send_timeout    60s;
        proxy_read_timeout    60s;              # 抓取接口内部 15s 超时，这里留足余量
    }

    # ② 前端静态文件 + 单页兜底
    location / {
        try_files $uri $uri/ /index.html;
    }

    # ③ 静态资源缓存：图片 7 天；css/js 只 1 小时，改完代码不用等一周才生效
    location ~* \.(png|jpg|jpeg|gif|svg|ico|webp|woff2?)$ {
        expires 7d;
        add_header Cache-Control "public";
        access_log off;
        try_files $uri =404;
    }

    location ~* \.(css|js)$ {
        expires 1h;
        add_header Cache-Control "public";
        try_files $uri =404;
    }

    # ④ 敏感文件不许从网页下载（.json 故意放行：前端离线样例可能要用 graph.json）
    location ~* \.(db|db-wal|db-shm|py|sql|env|log|out|bak)$ {
        deny all;
    }
}
EOF
```

> heredoc 的 **`'EOF'` 单引号不能去掉**，否则 `$uri`、`$host`、`$remote_addr` 会被 shell 展开成空字符串；配置能过 `nginx -t`，但反代丢真实 IP、静态文件匹配出怪问题。

```bash
# 【服务器】启用 + 删默认站点 + 测语法 + 生效
sudo ln -sf /etc/nginx/sites-available/culture-graph /etc/nginx/sites-enabled/culture-graph
sudo rm -f /etc/nginx/sites-enabled/default     # 不删，访问 IP 还是 "Welcome to nginx!"
sudo nginx -t                                   # 期望 syntax is ok / test is successful
sudo systemctl reload nginx                     # reload 不断连接；每次改完配置都要走这条
sudo systemctl enable nginx                     # 开机自启
sudo nginx -T | grep -n -A3 "location /api/"    # 确认生效的是哪份配置
```

以后改配置：`sudo nano /etc/nginx/sites-available/culture-graph`（`Ctrl+O` 存、回车、`Ctrl+X` 退）→ 永远按 **改 → `sudo nginx -t` → `sudo systemctl reload nginx`** 三步走。

## 8. 验证（从自己电脑打三条 curl）

```powershell
# 【你的 Windows 电脑 · PowerShell】
# 注意：PowerShell 5.1 里 curl 是 Invoke-WebRequest 的别名，必须写 curl.exe
curl.exe -s http://<公网IP>/api/health
curl.exe -s http://<公网IP>/api/topics
curl.exe -s "http://<公网IP>/api/graph?topic=%E5%85%B0%E4%BA%AD"   # %E5%85%B0%E4%BA%AD 就是"兰亭"
# 再加一条：确认请求真的走的是 80 端口 Nginx（期望 200 OK，Server 是 nginx 而不是 Flask/werkzeug）
curl.exe -I http://<公网IP>/
```

| 命令 | 看到什么算成功 | 不对就看 |
|---|---|---|
| `/api/health` | `{"code":0,...,"db":"ok","counts":{...}}`，`counts.nodes` 与第 5 章一致 | 连不上=80 没放行；502=后端没起（第 9 章 1） |
| `/api/topics` | `{"code":0,...,"topics":[{"name":"兰亭",...}]}`，数组不空 | 空数组=没导数据；404=`proxy_pass` 多斜杠（第 9 章 4） |
| `/api/graph?topic=兰亭` | `nodes`、`edges` 非空，每条边的 `source/target` 都能在 `nodes[].id` 里找到 | `code:1 NOT_FOUND`=主题名不对；悬空边=后端 bug |
| 浏览器开 `http://<公网IP>/` | 出页面，输入"兰亭"能出关系图 | 白屏=看 F12 Console（第 9 章 3） |

## 9. 常见问题排查表（现象 → 原因 → 排查 → 解决）

| # | 现象 | 可能原因 | 排查命令 | 解决 |
|---|---|---|---|---|
| 1 | **502 Bad Gateway** | 后端没起 / 崩了 / 绑错端口 | `tail -n 50 /var/www/culture-graph/backend/logs/run.out`；`ps -ef \| grep -v grep \| grep app.py`；`sudo ss -lntp \| grep 5000` | 按第 6 章重启；`ModuleNotFoundError` = 没激活 venv |
| 2 | 接口 **500** | Python 异常，traceback 在 app.log | `tail -n 100 logs/app.log`；`curl -s http://127.0.0.1:5000/api/health` | `no such table` = 回第 5 章建库；其余把 traceback 丢给 AI |
| 3 | **白屏**、只有标题 | ECharts 没加载 / JS 报错 / 写死了 `http://IP:5000` | F12 → Console、Network 看红的；`ls -l /var/www/culture-graph/frontend` | 补传文件；接口改回 `/api/...`；ECharts 换本地 `vendor/echarts.min.js` |
| 4 | 页面能开但 `/api` **404** | `proxy_pass` 结尾多了 `/`；配置没 reload | `curl -i http://127.0.0.1/api/topics`；`sudo nginx -T \| grep -A3 "location /api"` | 改成 `proxy_pass http://127.0.0.1:5000;`（无斜杠）→ `nginx -t` → `reload` |
| 5 | **CORS 报错** | 请求没走 `/api/*`；直接双击 html 用 `file://` 打开 | `curl -s -i -X OPTIONS http://127.0.0.1:5000/api/graph -H "Origin: http://example.com" -H "Access-Control-Request-Method: GET" \| grep -i access-control` | 确认 `CORS(app, resources={r"/api/*": {"origins": "*"}})`；用 `http://<公网IP>/` 打开页面 |
| 6 | **端口占用** `Address already in use` | 旧 app.py 没杀干净 | `sudo ss -lntp \| grep 5000`；`ps -ef \| grep app.py` | `pkill -f app.py`，`sleep 1` 再启动；别的程序占就 `sudo kill -9 <PID>` |
| 7 | **Permission denied** | 文件不是自己的；用过 `sudo pip`；nginx 读不到 | `ls -l`；`id`；`namei -l /var/www/culture-graph/frontend/index.html` | `sudo chown -R $USER:$USER /var/www/culture-graph`；目录 755、文件 644；别用 sudo pip |
| 8 | **中文乱码** | 文件不是 UTF-8；缺 `charset` | `file -i frontend/index.html`；`grep charset /etc/nginx/sites-available/culture-graph` | 文件另存为 UTF-8（无 BOM）；配置保留 `charset utf-8;` |
| 9 | SQLite **database is locked** | 开了多个 app.py；没开 WAL | `sqlite3 culture_graph.db "PRAGMA journal_mode;"`；`ps -ef \| grep app.py \| wc -l` | 必须输出 `wal`（不是就重建库）；只留一个进程；确认 `busy_timeout=5000` |
| 10 | 打开 IP 还是 **Welcome to nginx!** | `default` 没删 / 软链接没建 | `ls -l /etc/nginx/sites-enabled/`；`sudo nginx -T \| grep -n server_name` | `sudo rm -f /etc/nginx/sites-enabled/default`；重建软链接；`reload` |
| 11 | scp 报 **No such file or directory** | 本地路径错；中文路径没加引号；目标目录不存在 | 本地 `dir "C:\...\project\backend"`；服务器 `ls -l /var/www/culture-graph` | Windows 路径整体加双引号；先 `mkdir -p` 目标；传目录带 `-r` |
| 12 | **pip 装不上 / 很慢**；`venv` 报 **ensurepip is not available** | 直连 PyPI 超时；缺 venv 包 | `pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple -v`；`dpkg -l \| grep python3-venv` | 换清华源（不行换阿里源 `https://mirrors.aliyun.com/pypi/simple/`）；`sudo apt install -y python3-venv`（必要时 `python3.10-venv`）后 `rm -rf .venv` 重建 |
| 13 | 改了代码**页面没变化** | 浏览器缓存；旧进程还在跑 | `ps -ef \| grep app.py`（看启动时间）；`Ctrl+F5` 强刷 | 改 py 必须 `pkill` 再启动；css/js 引用后加 `?v=2` |
| 14 | `/api/import` 返回 **413** | `data.json` 超过 Flask 的 1MB 上限 | `ls -lh data.json`；`tail -n 20 logs/app.log` | 走命令行 `python3 import_data.py --file data.json` |
| 15 | 改了 scp 后服务器上还是旧文件 | 传错了目录 / 传到 `/root` | `ls -l /var/www/culture-graph/backend/app.py`；本地 `dir` 对比时间 | 目标路径写 `/var/www/culture-graph/backend/`，别用 `~` |

## 10. 更新与备份

```powershell
# 【你的 Windows 电脑】只改前端：传完不用重启后端，也不用 reload nginx
scp -r "C:\Users\xiaoc\Desktop\project\frontend" ubuntu@<公网IP>:/var/www/culture-graph/

# 只改后端某个文件：单独传，比整目录快
scp "C:\Users\xiaoc\Desktop\project\backend\app.py"   ubuntu@<公网IP>:/var/www/culture-graph/backend/app.py
scp "C:\Users\xiaoc\Desktop\project\backend\data.json" ubuntu@<公网IP>:/var/www/culture-graph/backend/data.json
```

```bash
# 【服务器】改了 py 必须重启（只改前端不用重启，Ctrl+F5 即可）
cd /var/www/culture-graph/backend
source .venv/bin/activate
set -a; source .env; set +a
pkill -f app.py && sleep 1
nohup python3 app.py > logs/run.out 2>&1 &
sleep 2 && curl -s http://127.0.0.1:5000/api/health

# 改了 data.json 要重导（先 --dry-run 看会动多少条）
python3 import_data.py --file data.json --dry-run
python3 import_data.py --file data.json
sqlite3 culture_graph.db "SELECT COUNT(*) FROM edges;"
```

**重导前注意**：`import_data.py` 是 upsert（同 id 覆盖），按 `backend.md` 5.7 的规则，**已核对记录被覆盖后会降级成"待核对"**——这是有意的（改过就要重核）。改了 `schema.sql` 的先备份再 `python3 -m database --init`（建表是 `IF NOT EXISTS`，不删数据）。

```bash
# 【服务器】SQLite 定时备份：建目录 + 进 crontab + 立刻验证一次
mkdir -p /var/www/culture-graph/backup
crontab -e          # 选 1（nano），在末尾加下面这一行后保存

0 3 * * * sqlite3 /var/www/culture-graph/backend/culture_graph.db ".backup '/var/www/culture-graph/backup/cg-$(date +\%Y\%m\%d).db'" && find /var/www/culture-graph/backup -name 'cg-*.db' -mtime +14 -delete

# 手动验证 + 恢复演练（备份没演练过恢复，等于没有备份）
sqlite3 /var/www/culture-graph/backend/culture_graph.db ".backup '/var/www/culture-graph/backup/cg-test.db'"
sqlite3 /var/www/culture-graph/backup/cg-test.db "SELECT COUNT(*) FROM nodes;"   # 数字与线上一致
# 恢复：pkill -f app.py → cp backup/cg-YYYYMMDD.db backend/culture_graph.db → 重启
```

三个坑：① crontab 里 **`%` 必须写成 `\%`**，否则 cron 当换行处理、命令直接失效；② 必须用 `.backup` 而不是 `cp`（WAL 模式下还有 `-wal`、`-shm` 伙伴文件，直接拷会丢最后几条写）；③ 备份文件在 `/var/www/culture-graph/backup/`，别放在网站目录里被公网下载（第 7 章 ④ 已经挡了 `.db`）。

## 11. 可选进阶（每条不做也能演示，别在答辩前一天动）

**11.1 systemd 开机自启**（`nohup` 的进程在服务器重启后会消失；用了 systemd 后就别再同时用 nohup）

```bash
# 【服务器】
sudo tee /etc/systemd/system/culture-graph.service > /dev/null << 'EOF'
[Unit]
Description=Culture Graph Flask API (course project)
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/var/www/culture-graph/backend
Environment="LLM_ENABLED=0"
Environment="IMPORT_TOKEN=<你的口令>"
ExecStart=/var/www/culture-graph/backend/.venv/bin/python3 app.py
Restart=always
RestartSec=3
StandardOutput=append:/var/www/culture-graph/backend/logs/run.out
StandardError=append:/var/www/culture-graph/backend/logs/run.out
[Install]
WantedBy=multi-user.target
EOF

pkill -f app.py                              # 先停 nohup 那个，避免抢 5000 端口
sudo systemctl daemon-reload
sudo systemctl enable --now culture-graph
sudo systemctl status culture-graph --no-pager
journalctl -u culture-graph -n 50 --no-pager  # 看日志；以后重启：sudo systemctl restart culture-graph
```

**11.2 gunicorn（worker 必须为 1）**

```bash
# 【服务器】比 Flask 自带服务器稳一点，但 -w 只能 1
# 原因：SQLite 写入串行，多 worker 互抢锁 → database is locked（第 9 章 9）；2 核 2G 上 -w 1 完全够
cd /var/www/culture-graph/backend && source .venv/bin/activate
pip install gunicorn==22.0.0
pkill -f app.py && sleep 1
nohup .venv/bin/gunicorn -w 1 -b 127.0.0.1:5000 app:app --timeout 60 \
  --access-logfile logs/access.log --error-logfile logs/gunicorn.err.log > logs/run.out 2>&1 &
```

**11.3 免费 HTTPS（要域名，三行；没域名就跳过，HTTP 演示完全够用）**

```bash
# 【服务器】前提：域名 A 记录已指向 <公网IP>，且防火墙放行 443
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d <域名>        # 提示时选 2（强制跳转 https）
sudo certbot renew --dry-run          # 验证自动续期
```

## 12. 答辩前 30 分钟检查清单

- [ ] 服务器没欠费、没到期（控制台看一眼，别上台时被停机）
- [ ] `curl.exe -s http://<公网IP>/api/health` 返回 `code:0`、`db:"ok"`
- [ ] 浏览器打开网址，搜"兰亭"能出关系图（上台前 5 分钟再刷一次，避免首包慢）
- [ ] **提前在两台设备上打开过网址**（自己笔记本 + 手机/队友电脑），都成功；手机 4G（不连校园 WiFi）也能开
- [ ] 点一个节点、点一条连线，右侧面板出详情和依据（真操作，不只动嘴）
- [ ] 提交一条纠错看到"已提交，待审核"；手动加一个节点 + 一条边返回 `code:0`，刷新后还在
- [ ] 抓取按钮点一次，有结果或提示"抓取失败，可稍后重试"（不能 500 白屏）
- [ ] `/api/stats` 的 `records > 100` 且 `verified_ratio > 0.60`，截图进 PPT，且 PPT 上的数字与现场一致
- [ ] **准备好离线备份：本地跑一份**（本机 `python3 app.py` + 直接开 `index.html`），公网挂了还能演
- [ ] **知道日志在哪**：`/var/www/culture-graph/backend/logs/run.out`、`app.log`、`/var/log/nginx/culture-graph.error.log`，以及 `tail -n 50` 怎么用

## 13. 自查：这份文档能不能照着一步步做下来

| 章 | 能照着做吗 | 最容易卡在哪 |
|---|---|---|
| 1 服务器配置 | 能 | 买成 CVM；系统选 24.04 导致包名对不上 |
| 2 控制台 | 能，但最花时间 | 防火墙手滑加了 5000；重装后忘了密码；`ubuntu`/`root` 试错 |
| 3 装环境 | 能 | **忘了 `source .venv/bin/activate`**，后面 pip 全装到系统里 |
| 4 上传 | 能 | 中文路径没加引号；目标目录没建；PowerShell 把 `curl` 当别名 |
| 5 初始化数据 | 能 | `--dry-run` 有 errors 却硬跑；没看 `PRAGMA journal_mode` 是不是 `wal` |
| 6 启动后端 | 能 | **不在 backend 目录启动**；环境变量没导出 |
| 7 Nginx | 能（整段可贴） | heredoc 的 `'EOF'` 引号被删；`proxy_pass` 加结尾斜杠；忘了 `nginx -t` |
| 8 验证 | 能 | 用 `curl` 而非 `curl.exe`；中文参数没编码 |
| 9 排查 | 能 | 照表敲能定位 90%，但读 traceback 还得现场练一次 |
| 10 更新备份 | 能 | cron 里 `%` 没转义；用 `cp` 备份 WAL 库 |
| 11 进阶 | 能，**建议不做** | systemd 与 nohup 同时跑抢 5000；手改 gunicorn 成 `-w 2` |
| 12 清单 | 能 | 到现场才发现没在手机或 4G 下试过 |

**结论：能，前提是严格按顺序做**——第 3 章的 venv 和第 5 章的 WAL 是两条地基，跳过任何一条，后面所有排查都会指向错误方向。**最容易卡住的是 3.3 的 venv 激活**：它没有任何报错，只是让你之后所有命令都作用在错误的地方；唯一可靠的判断是 `which python3` 必须以 `/var/www/culture-graph/backend/.venv/` 开头。

**这份文档还缺什么（诚实交代）**：

1. **数据内容**：史料与来源 URL 归 `docs/data.md`；本文件只管"怎么把 JSON 塞进库"，不保证内容正确。
2. **ECharts 离线化**：若 `index.html` 用 CDN 引 ECharts，教室断网就白屏，应由前端把 `echarts.min.js` 放 `frontend/vendor/`（`docs/frontend.md` 的范围，这里只能提醒）。
3. **备份恢复没演练**：第 10 章给了恢复命令，但"恢复后数据是否一致"要答辩前真跑一次；另需注意多人同时 scp 会互相覆盖，建议约定只有一个人能往服务器传代码；国内服务器绑域名严格说还要备案，11.3 只给了技术步骤。
