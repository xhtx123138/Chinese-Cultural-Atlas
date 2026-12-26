# 09 · 把项目托管到 GitHub

> 建议仓库根目录：`<PROJECT_ROOT>\课题V3`
> 这样包含采集台、网站、部署文档；不要把旧 `课题8-v2`、zips、exe 一起提交。

## 1. 先准备（只做一次）

安装 Git：

```powershell
git --version
```

没有的话去 <https://git-scm.com/download/win> 下载安装。

配置名字/邮箱（提交记录用）：

```powershell
git config --global user.name "你的名字"
git config --global user.email "你的邮箱"
```

## 2. 在本地建仓库

```powershell
cd <PROJECT_ROOT>\课题V3
git init
git branch -M main
git add .
git commit -m "课题8 文脉山河：采集台 + 网站 + 部署"
```

## 3. 在 GitHub 建空仓库

浏览器打开 <https://github.com/new>：

- Repository name：`wenmai-shanhe`（或你喜欢的名字）
- 选 **Private**（推荐；服务器信息/人工资料不公开）
- **不要**勾选 “Add a README/.gitignore/license”，本地已经有了
- 点 Create repository

## 4. 推上去

GitHub 会给你一个地址。用 HTTPS：

```powershell
git remote add origin https://github.com/你的用户名/wenmai-shanhe.git
git push -u origin main
```

第一次推送会弹登录：用 GitHub 账号 + **Personal Access Token**（不是账号密码）。

生成 token：GitHub → Settings → Developer settings → Personal access tokens →
Tokens (classic) → Generate new token → 勾 `repo` → 复制保存。

或者用 GitHub CLI（更简单）：

```powershell
winget install GitHub.cli
gh auth login
gh repo create wenmai-shanhe --private --source=. --remote=origin --push
```

## 5. 哪些文件不会上传

仓库里的 `.gitignore` 已排除：

- `frontend/dist/`（构建产物，服务器上 `pnpm build` 生成）
- `backend/server-dist/`（Windows exe，23MB）
- `*.zip`（交付包）
- `__pycache__/`、`.env`、数据库、运行日志
- `data/media/` 下除 `human/` 和 `authorizations.json` 外的图片
- `data/source/*.docx`（原始人工 docx，体积/版权原因）

人工授权的 10 张图会保留：

```text
data/media/human/*.jpeg|png
data/media/authorizations.json
```

## 6. 重要：GitHub 不是运行环境

- GitHub 只存代码；
- **GitHub Pages 不能跑 Python 后端**（导入、校对、动态 API 会失效）；
- 完整网站要继续跑在腾讯云/服务器上；
- 如果你只想展示静态页面，可以只发布 `frontend/dist`，但只能看，不能导入/校对。

## 7. 之后更新

```powershell
cd <PROJECT_ROOT>\课题V3
git add .
git commit -m "说明这次改了什么"
git push
```

## 8. 不想公开服务器信息

- 仓库选 Private；
- 不要把 `.env`、SSH 密码、`/etc/wenmai.env` 写进任何文件；
- 部署记录里只写 IP/端口/目录，不写密码和 token；
- token 只放服务器 `.env` 和你的密码管理器。
