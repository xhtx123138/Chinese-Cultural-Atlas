# Chinese Cultural Atlas · 文脉山河

**Interactive Chinese Cultural Theme Knowledge Graph & Dual-End Curation System**  
**交互式中国传统文化主题关联地图与双端采集校对系统**

> An end-to-end Digital Humanities web platform and local data-curation workbench developed through a 6-member **Vibe Coding** collaborative workflow for the *Mobile Informatization* course (Task 8 — Challenge Tier).  
> 本项目面向《移动信息化》课程任务八（挑战层），由 6 人小组采用 **Vibe Coding** 协作模式完成，包含「文脉山河」Web 互动展示平台与本地「文脉采集台」双端系统。

[Highlights / 项目亮点](#highlights--项目亮点) · [Architecture / 系统架构](#system-architecture--evolution--系统架构与演进) · [Gallery / 界面预览](#interface-gallery--界面预览) · [Structure / 目录结构](#repository-structure--目录结构) · [Quick Start / 快速启动](#quick-start--快速启动) · [Team / 团队分工](#team-division--团队分工)

---

## Highlights / 项目亮点

### Dual-End Decoupled Architecture · 双端解耦架构
- **Local Crawler Workbench (`crawler/`)**: Zero-dependency Python stdlib + SQLite (6 tables) + light/dark Web UI for multi-source scraping, text cleaning, 5-factor rule confidence scoring, optional DeepSeek API verification, geocoding, and human sign-off.  
  **本地「文脉采集台」（`crawler/`）**：零第三方依赖 Python 标准库 + SQLite（6 张表）+ 深浅双色 Web 界面，支持 10 个预设文化源抓取、文本清洗、5 因子规则置信度评分、可选 DeepSeek API 辅助校验、地理编码与人工复核签字。
- **Interactive Web Platform (`web/`)**: React 18 + TypeScript + Vite frontend paired with a zero-dependency Python `http.server` backend (`legacy` + `/api/ui/*` dual API layers), engineered to run smoothly both locally and on lightweight 2C2G cloud servers.  
  **「文脉山河」Web 平台（`web/`）**：React 18 + TypeScript + Vite 前端搭配零依赖 Python `http.server` 后端（`legacy` 兼容层 + `/api/ui/*` 投影层），兼顾本地离线运行与双核 2G 轻量级云服务器部署。

### Evidence-First Cultural Dataset · 循证文化数据集（V3 实测快照）
- **Scale / 数据规模**: **84 Entries** (37 works, 32 figures, 10 places, 5 events) and **75 Relations** (**159 primary records** total).  
  全站收录 **84 条词条**（作品 37、人物 32、地点 10、事件 5）与 **75 条关系**，合计 **159 条主记录**。
- **Themes & Geography / 主题与地理**: **4 Themes** — Lanting (兰亭, 30/29), Huangzhou (黄州, 23/23), Mount Lu (庐山, 23/19), and Kuaiji (会稽, 8/4); **11 Map Points**, **32 Built-in Historical Gazetteer Places** (+ optional OpenStreetMap Nominatim lookup), and **10 Authorized Cultural Artifact Images**.  
  覆盖 **4 个文化主题**（兰亭 30/29、黄州 23/23、庐山 23/19、会稽 8/4），标注 **11 处地图点位**，内置 **32 处历史文化地名库**（支持可选 Nominatim 联网编码），挂载 **10 张已授权高清文物图像**。
- **Human-in-the-Loop Policy / 人工签字底线**: Automated confidence scores (rule + optional LLM) never auto-verify records; explicit human source inspection and sign-off are strictly enforced.  
  机器置信度（规则分 + 可选大模型辅助）绝不代人签字，任何词条与关系均须人工核对原文并签名后方可转为“已核对”。

### Interactive Experience & Security Hardening · 互动体验与安全加固
- **Cultural Exploration / 文化探索与互动**: Xuan-paper & jade visual design (`#F7F4EA` / `#4D7A66` / `#A8442F`), zoomable `d3-geo` China map, 4-mode search with 1-hop relation expansion, radial ego/full relation graph, lightweight **CSS 3D Calligraphy & Art Exhibition**, and **6 Cultural Mini-Games**.  
  采用宣纸青绿国风视觉（`#F7F4EA` / `#4D7A66` / `#A8442F`），集成可缩放 `d3-geo` 山河舆图、四维筛选与一跳关联检索、ego/全景径向关系图谱、轻量级 **CSS 3D 书画展厅**与 **6 种古代文化小游戏**。
- **Operations & Security / 运维与安全加固**: Online `.zip` package import (`/admin`), batch curation & dynamic topic management (`/curate`), plus **5 backend security hardening measures** (token auth on feedback reads, 429 rate-limiting, CSP & security headers, strict CORS, stack-trace redaction).  
  提供 `/admin` 采集包导入、`/curate` 批量校对与动态主题管理，并完成 **5 项后端轻量安全加固**（纠错读取 Token 鉴权、5 分钟 8 次失败 429 限流、CSP 等安全响应头、收敛 CORS、屏蔽异常堆栈）。

---

## System Architecture & Evolution / 系统架构与演进

### Dual-End Decoupled Architecture · 双端解耦系统总体架构

![Dual-End System Architecture](docs/diagrams/fig2_architecture.png)

### Four-Stage Vibe Coding Workflow (`v1.0` -> `v3.0`) · 四阶段 Vibe Coding 协作演进路径

![Vibe Coding Collaboration Workflow](docs/diagrams/fig1_workflow.png)

> **Retrospective Version Control / 历史版本回溯说明**：  
> Because this project originally iterated locally before migrating to GitHub, major milestones have been reconstructed into clean, sanitized Git commits and tags (`v1.0-spec-and-review`, `v2.0-unified-contracts`, `v3.0-release`), with full sanitized historical records preserved under [`dev-archive/`](dev-archive/README.md).  
> 由于项目早期在本地多版本迭代后统一迁移至 GitHub，仓库已按真实开发轨迹重建 3 个脱敏里程碑提交与 Tag（`v1.0-spec-and-review` → `v2.0-unified-contracts` → `v3.0-release`），完整脱敏开发档案存放于 [`dev-archive/`](dev-archive/README.md)。

---

## Interface Gallery / 界面预览

| Interactive Cultural Atlas (`/`) · 山河舆图首页 | Entry Detail & Artifact Card (`/entry/:id`) · 词条详情与文物图 |
| :---: | :---: |
| ![Home Atlas](web/docs/screenshots/web-home.png) | ![Entry Detail](web/docs/screenshots/web-entry-human.png) |

| CSS 3D Exhibition (`/exhibition`) · CSS 3D 书画展厅 | 6 Cultural Mini-Games (`/games`) · 6 种古代文化小游戏 |
| :---: | :---: |
| ![CSS 3D Exhibition](web/docs/screenshots/web-exhibition.png) | ![Cultural Mini-Games](web/docs/screenshots/web-games-v2.png) |

| Online Curation & Dynamic Topics (`/curate`) · 在线校对与主题管理 | Local Crawler Workbench (`crawler/`) · 本地文脉采集台 |
| :---: | :---: |
| ![Online Curation](web/docs/screenshots/web-curate.png) | ![Crawler Workbench](crawler/previews/light.png) |

---

## Repository Structure / 目录结构

```text
chinese-cultural-atlas/
├── README.md                  # Bilingual project overview, architecture & quick start / 中英双语说明文档
├── .gitignore                 # Excludes binaries, zips, databases, secrets & raw docx / 忽略规则
├── web/                       # V3 Web Platform / V3 网站平台源码与数据
│   ├── backend/               # Zero-dependency Python HTTP server (server.py) & geocoder (geo.py) / 零依赖后端与地名编码
│   ├── frontend/              # React 18 + TypeScript + Vite + d3-geo frontend / 前端源码
│   ├── data/                  # Legacy v2 data, projected UI JSON, gazetteer & 10 authorized images / 数据与授权图
│   ├── tools/                 # Data projection (build_ui_data.py) & idempotent docx merger / 数据转换与合并脚本
│   ├── deploy/                # Sanitized Nginx & systemd deployment templates / 脱敏部署模板
│   └── docs/                  # Unified architecture, data/API contracts (00-10) & screenshots / 契约文档与截图
├── crawler/                   # V3 Local Cultural Crawler Workbench / V3 本地文脉采集台
│   ├── src/                   # Zero-dependency Python stdlib + SQLite + native Web UI / 采集台源码
│   ├── previews/              # Light/dark mode, candidate table, review drawer & settings previews / 界面预览图
│   └── docs/                  # Workbench usage guide & bugfix notes / 使用说明与修复记录
├── docs/
│   └── diagrams/              # High-DPI workflow & system architecture diagrams / 高清架构与演进图
└── dev-archive/               # Sanitized Retrospective Development Archive / 脱敏开发历史存档
    ├── README.md              # Evolution guide across V1 -> V2 -> V3 / 存档说明
    ├── v1-spec-pack/          # V1 module specs, UI prompt, conflict audit & decision checklist / V1文档与冲突审查
    ├── v1-cli-crawler/        # Early CLI data pipeline before UI refactoring / 早期命令行数据工具
    ├── v2-handoff-docs/       # V2 handoff & task checklists / V2交接与任务清单
    └── session-logs/          # Sanitized DeepSeek Vibe Coding digest, key prompts & transcript / 脱敏对话与提示词记录
```

---

## Quick Start / 快速启动

### Prerequisites / 环境要求

- **Python 3.10+**: Zero third-party `pip` dependencies required for both `web/backend` and `crawler/src`.（网站后端与采集台均仅依赖 Python 标准库，无需安装额外 Python 包。）
- **Node.js 18+ & `pnpm`**: Required only when developing or building the React frontend (`web/frontend`).（仅编译或二次开发前端页面时需要。）

### 1. Run the Web Platform / 启动「文脉山河」Web 平台 (`web/`)

Build the frontend once / 先构建前端静态产物：

```bash
cd web/frontend
pnpm install
pnpm build
```

Start the zero-dependency Python backend / 启动零依赖 Python 后端：

```powershell
# Windows PowerShell
cd web/backend
$env:IMPORT_TOKEN="test-token"
$env:REVIEW_TOKEN="test-token"
python server.py
```

```bash
# Linux / macOS
cd web/backend
IMPORT_TOKEN="test-token" REVIEW_TOKEN="test-token" python3 server.py
```

Open `http://127.0.0.1:5000/` (if port 5000 is occupied locally, the server automatically falls back to `5001–5019` and prints the active URL / 本地若 5000 端口被占，程序将自动顺延至 `5001–5019` 并在控制台打印实际地址):

- `/` — Home Cultural Atlas / 山河舆图首页
- `/search` — Multi-Filter Search / 多维与关联检索
- `/exhibition` — CSS 3D Exhibition / CSS 3D 书画展厅
- `/games` — 6 Cultural Mini-Games / 6 种古代文化小游戏
- `/admin` — `.zip` Package Import (`IMPORT_TOKEN`) / 采集包导入后台
- `/curate` — Curation & Dynamic Topics (`REVIEW_TOKEN`) / 数据校对与动态主题管理

### 2. Run the Local Crawler Workbench / 启动本地「文脉采集台」(`crawler/`)

```bash
cd crawler/src
python app.py
```

Open `http://127.0.0.1:5100/` to search and fetch from 10 preset cultural sources, run 5-factor rule scoring (with optional DeepSeek API verification configurable inside the UI Settings page), review and geocode records, export a standard `.zip` package, and import it into the web platform via `/admin`.  
打开 `http://127.0.0.1:5100/` 即可从 10 个预设文化源自动抓取或手动粘贴文本，执行 5 因子规则评分（可在设置页选配 DeepSeek API 辅助审核）、地名编码与人工复核，最后导出标准 `.zip` 包并在主网站 `/admin` 一键导入。

---

## Team Division / 团队分工

| Member / 成员 | Role / 角色 | Core Contributions / 核心职责 |
| :--- | :--- | :--- |
| **梁恩垌** | Product Lead & Coordinator<br/>总策划与统筹 | Scope definition, cross-module conflict auditing, Vibe Coding prompt orchestration, version freezing & integration.<br/>总体范围定界、多人文档冲突审查、提示词工程统筹、版本冻结与集成。 |
| **尹欢** | Manual Data Curation<br/>人工数据收集 | Classical literature excerpts across 4 themes, 10 high-resolution cultural images, metadata & display authorization.<br/>四主题古籍史料摘录、10 张高清文物图搜集、元数据整理与展示授权确认。 |
| **节世博** | Crawler Engineering<br/>采集程序开发 | Early CLI pipeline, Local Crawler Workbench requirements, multi-source scraping, cleaning & package export workflow.<br/>早期命令行工具构建、本地采集台需求设计、多源抓取清洗与打包链路验证。 |
| **陈梓帆** | Backend Engineering<br/>后端开发 | 16 legacy API contracts, dual-layer API integration, package import & remapping, backend security hardening.<br/>底层 16 接口契约设计、双层 API 对接、采集包导入重映射与安全加固验证。 |
| **艾嘉明** | Frontend Engineering<br/>前端开发 | Xuan-paper & jade visual design, interactive `d3-geo` map, entry page, CSS 3D exhibition & cultural mini-games.<br/>宣纸青绿视觉定位、中国地图与词条交互、CSS 3D 展厅与 6 种文化小游戏调优。 |
| **白正冠** | QA & Verification<br/>测试与验收 | Test cases, cross-stage regression checks, black-box security issue tracking & acceptance verification.<br/>测试用例编写、跨阶段回归检查、黑盒安全问题排查与验收清单核对。 |

---

## Disclaimers & Notes / 声明与注意事项

1. **Map Base Layer / 地图底图声明**: The bundled `china.geo.json` is a simplified GeoJSON strictly for academic coursework demonstration. Any public production deployment must replace it with an officially approved standard map with a valid review number (审图号).  
   仓库内 `china.geo.json` 为课程演示用简化底图，若用于面向公众的正式发布，必须替换为具备规范审图号的标准地图服务。
2. **Cultural Imagery / 文物图片授权**: The 10 images under `web/data/media/human/` are logged in `web/data/media/authorizations.json` for coursework demonstration only; commercial redistribution requires separate authorization.  
   `web/data/media/human/` 下 10 张人工收集文物图已登记于 `authorizations.json`，仅限课程展示用途，商业或二次转载须另行取得授权。
3. **Security Hygiene / 部署安全提示**: Replace default local tokens (`test-token`) with strong random strings and configure HTTPS with a reverse proxy before exposing any instance to the public internet.  
   公网部署前务必替换本地默认口令（`test-token`）为高强度随机口令，并通过域名与反向代理启用 HTTPS 加密传输。
