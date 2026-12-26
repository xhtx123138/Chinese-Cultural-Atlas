# 文脉山河（Chinese Cultural Atlas）

<p align="center">
  <a href="README.md">English</a> | <strong>简体中文</strong>
</p>

> **交互式中国传统文化主题关联地图与双端采集校对系统**  
> 本项目面向《移动信息化》课程任务八（挑战层），由 6 人小组采用 **Vibe Coding** 协作模式完成，包含「文脉山河」Web 互动展示平台与本地「文脉采集台」双端系统。

[项目亮点](#项目亮点) · [系统架构与演进](#系统架构与演进) · [界面预览](#界面预览) · [目录结构](#目录结构) · [快速启动](#快速启动) · [团队分工](#团队分工)

---

## 项目亮点

- **双端解耦架构**：
  - **本地「文脉采集台」（`crawler/`）**：零第三方依赖 Python 标准库 + SQLite（6 张表）+ 深浅双色 Web 界面，支持 10 个预设文化源抓取、文本清洗、5 因子规则置信度评分、可选 DeepSeek API 辅助校验、地理编码与人工复核签字。
  - **「文脉山河」Web 平台（`web/`）**：React 18 + TypeScript + Vite 前端搭配零依赖 Python `http.server` 后端（`legacy` 兼容层 + `/api/ui/*` 投影层），兼顾本地离线运行与双核 2G 轻量级云服务器部署。
- **循证文化数据集（V3 实测快照）**：
  - 全站收录 **84 条词条**（作品 37、人物 32、地点 10、事件 5）与 **75 条关系**，合计 **159 条主记录**。
  - 覆盖 **4 个文化主题**：兰亭（30/29）、黄州（23/23）、庐山（23/19）、会稽（8/4）。
  - 标注 **11 处地图点位**，内置 **32 处历史文化地名库**（支持可选 OpenStreetMap Nominatim 联网编码），挂载 **10 张已授权高清文物图像**。
  - **人工签字底线**：机器置信度（规则分 + 可选大模型辅助）绝不代人签字，任何词条与关系均须人工核对原文并签名后方可转为“已核对”。
- **沉浸互动与安全加固**：
  - 采用宣纸青绿国风视觉（`#F7F4EA` / `#4D7A66` / `#A8442F`），集成可缩放 `d3-geo` 山河舆图、四维筛选与一跳关联检索、ego/全景径向关系图谱、轻量级 **CSS 3D 书画展厅**与 **6 种古代文化小游戏**。
  - 提供 `/admin` 采集包导入、`/curate` 批量校对与动态主题管理，并完成 **5 项后端轻量安全加固**（纠错读取 Token 鉴权、5 分钟 8 次失败 429 限流、CSP 等安全响应头、收敛 CORS、屏蔽异常堆栈）。

---

## 系统架构与演进

### 双端解耦系统总体架构

![双端解耦系统总体架构](docs/diagrams/fig2_architecture.png)

### 四阶段 Vibe Coding 协作演进路径（`v1.0` → `v3.0`）

![四阶段 Vibe Coding 协作演进路径](docs/diagrams/fig1_workflow.png)

> **历史版本回溯说明**：由于项目早期在本地多版本迭代后统一迁移至 GitHub，仓库已按真实开发轨迹重建 3 个脱敏里程碑提交与 Tag（`v1.0-spec-and-review` → `v2.0-unified-contracts` → `v3.0-release`），完整脱敏开发档案存放于 [`dev-archive/`](dev-archive/README.zh-CN.md)。

---

## 界面预览

| 山河舆图首页（`/`） | 词条详情与文物图（`/entry/:id`） |
| :---: | :---: |
| ![山河舆图首页](web/docs/screenshots/web-home.png) | ![词条详情页](web/docs/screenshots/web-entry-human.png) |

| CSS 3D 书画展厅（`/exhibition`） | 6 种古代文化小游戏（`/games`） |
| :---: | :---: |
| ![CSS 3D 书画展厅](web/docs/screenshots/web-exhibition.png) | ![古代文化小游戏](web/docs/screenshots/web-games-v2.png) |

| 在线校对与主题管理（`/curate`） | 本地文脉采集台（`crawler/`） |
| :---: | :---: |
| ![在线校对与主题管理](web/docs/screenshots/web-curate.png) | ![本地文脉采集台](crawler/previews/light.png) |

---

## 目录结构

```text
Chinese-Cultural-Atlas/
├── README.md                  # 英文说明文档
├── README.zh-CN.md            # 简体中文说明文档（本文件）
├── .gitignore                 # 忽略规则（排除 exe/zip/数据库/敏感配置/原始 docx）
├── web/                       # V3「文脉山河」Web 平台
│   ├── backend/               # 零依赖 Python 后端（server.py）与地名编码（geo.py）
│   ├── frontend/              # React 18 + TypeScript + Vite + d3-geo 前端源码
│   ├── data/                  # Legacy v2 数据、投影 UI JSON、地名库与 10 张已授权文物图
│   ├── tools/                 # 数据投影脚本（build_ui_data.py）与人工 Word 幂等合并脚本
│   ├── deploy/                # 脱敏版 Nginx 与 systemd 部署模板
│   └── docs/                  # 统一架构、数据/接口契约文档（00-10）与界面截图
├── crawler/                   # V3 本地「文脉采集台」
│   ├── src/                   # 零依赖 Python 标准库 + SQLite + 原生 Web UI 源码
│   ├── previews/              # 浅色/深色模式、候选表、复核抽屉与设置页截图
│   └── docs/                  # 采集台使用说明与修复记录
├── docs/
│   └── diagrams/              # 高清协作演进图与双端系统架构图
└── dev-archive/               # 脱敏开发历史存档
    ├── README.md              # 英文存档导览
    ├── README.zh-CN.md        # 简体中文存档导览
    ├── v1-spec-pack/          # V1 多模块文档、UI 提示词、冲突审查报告与决策清单
    ├── v1-cli-crawler/        # 重构前的早期命令行数据工具
    ├── v2-handoff-docs/       # V2 交接文档与任务清单
    └── session-logs/          # 脱敏版 DeepSeek 对话摘要、7 条关键提示词与全量记录
```

---

## 快速启动

### 环境要求

- **Python 3.10+**：网站后端与本地采集台均仅依赖 Python 标准库，无需 `pip install` 任何第三方依赖。
- **Node.js 18+ 与 `pnpm`**：仅在二次开发或重新构建前端静态产物（`web/frontend`）时需要。

### 1. 启动「文脉山河」Web 平台（`web/`）

先构建前端静态产物：

```bash
cd web/frontend
pnpm install
pnpm build
```

启动零依赖 Python 后端：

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

浏览器打开 `http://127.0.0.1:5000/`（本地若 5000 端口被占，程序将自动顺延至 `5001–5019` 并在控制台打印实际地址）：

- `/`：山河舆图首页
- `/search`：多维与一跳关联检索
- `/exhibition`：CSS 3D 书画展厅
- `/games`：6 种古代文化小游戏
- `/admin`：采集包 `.zip` 导入后台（填入 `IMPORT_TOKEN`）
- `/curate`：数据校对与动态主题管理（填入 `REVIEW_TOKEN`）

### 2. 启动本地「文脉采集台」（`crawler/`）

```bash
cd crawler/src
python app.py
```

浏览器打开 `http://127.0.0.1:5100/` 即可从 10 个预设文化源自动抓取或手动粘贴文本，执行 5 因子规则评分（可在设置页选配 DeepSeek API 辅助审核）、地名编码与人工复核，导出标准 `.zip` 包后在主网站 `/admin` 一键导入。

---

## 团队分工

| 成员 | 角色 | 核心职责 |
| :--- | :--- | :--- |
| **梁恩垌** | 总策划与统筹 | 总体范围定界、多人文档冲突审查与裁决、Vibe Coding 提示词工程统筹、版本冻结与集成 |
| **尹欢** | 人工数据收集 | 四主题古籍史料摘录、10 张高清文物图搜集、元数据整理与展示授权确认 |
| **节世博** | 采集程序开发 | 早期命令行工具构建、本地采集台需求设计、多源抓取清洗与打包链路验证 |
| **陈梓帆** | 后端开发 | 底层 16 接口契约设计、双层 API 对接、采集包导入重映射与安全加固验证 |
| **艾嘉明** | 前端开发 | 宣纸青绿视觉定位、交互式 `d3-geo` 地图、词条详情页、CSS 3D 展厅与 6 种文化小游戏调优 |
| **白正冠** | 测试与验收 | 测试用例编写、跨阶段回归检查、黑盒安全问题排查与验收清单核对 |

---

## 声明与注意事项

1. **地图底图声明**：仓库内 `china.geo.json` 为课程演示用简化底图，若用于面向公众的正式发布，必须替换为具备规范审图号的标准地图服务。
2. **文物图片授权**：`web/data/media/human/` 下 10 张人工收集文物图已登记于 `authorizations.json`，仅限课程展示用途，商业或二次转载须另行取得授权。
3. **部署安全提示**：公网部署前务必替换本地默认口令（`test-token`）为高强度随机口令，并通过域名与反向代理启用 HTTPS 加密传输。
