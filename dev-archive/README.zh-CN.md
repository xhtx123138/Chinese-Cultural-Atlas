# 开发记录存档（`dev-archive/`）

<p align="center">
  <a href="README.md">English</a> | <strong>简体中文</strong>
</p>

本目录完整留存「文脉山河（Chinese Cultural Atlas）」项目在接入 GitHub 版本控制之前的脱敏演进资料，并已按开发轨迹同步标记为 3 个里程碑 Git Tag（`v1.0-spec-and-review` → `v2.0-unified-contracts` → `v3.0-release`）。

## 目录说明

| 目录 | 里程碑 | 归档内容 |
| :--- | :---: | :--- |
| `v1-spec-pack/` | `v1.0` | V1 多模块设计文档、前端 UI 提示词（`ui-design-prompt.md`）、P0/P1/P2 冲突审查报告（`conflict-audit-report.md`）与决策清单（`decision-checklist.md`）。 |
| `v1-cli-crawler/` | `v1.0` | 重构为图形化采集台之前的早期命令行数据脚本与样例数据集。 |
| `v2-handoff-docs/` | `v2.0` | V2 统一交接文档、任务清单、交付清单与 V1 旧版接口契约参考。 |
| `session-logs/` | `v2.0` | 脱敏后的 DeepSeek Vibe Coding 对话记录：45 轮结构化摘要（`session-digest.md`）、7 条关键提示词迭代底稿（`prompt-iterations.md`）及全量脱敏原始记录（`session-transcript-sanitized.md`）。 |

## 脱敏与排除原则

所有归档文本均已通过自动化脱敏与复核，彻底移除了历史服务器公网 IP、SSH 密码、生产口令、Basic Auth 凭据与本机路径；可执行程序（`.exe`）、压缩包（`.zip`）、原始 `.docx` 与运行态数据库均已通过 `.gitignore` 严格排除。
