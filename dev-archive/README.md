# Development Archive · 开发记录存档 (`dev-archive/`)

This directory preserves the sanitized engineering evolution of **Chinese Cultural Atlas (文脉山河)**, originally developed through a multi-member Vibe Coding workflow before formal Git version control was adopted. Major milestones have also been reconstructed into Git tags (`v1.0-spec-and-review` -> `v2.0-unified-contracts` -> `v3.0-release`).

本目录完整留存「文脉山河（Chinese Cultural Atlas）」项目在接入 GitHub 版本控制之前的脱敏演进资料，并已按开发轨迹同步标记为 3 个里程碑 Git Tag（`v1.0-spec-and-review` → `v2.0-unified-contracts` → `v3.0-release`）。

---

## Directory Guide / 目录说明

| Path / 目录 | Milestone / 里程碑 | Contents / 归档内容 |
| :--- | :---: | :--- |
| `v1-spec-pack/` | `v1.0` | Initial multi-module specifications, UI design prompt (`ui-design-prompt.md`), conflict audit report (`conflict-audit-report.md`), and decision checklist (`decision-checklist.md`).<br/>V1 多模块设计文档、前端 UI 提示词、P0/P1/P2 冲突审查报告与决策清单。 |
| `v1-cli-crawler/` | `v1.0` | Early CLI data pipeline and sample datasets prior to refactoring into the standalone Web UI workbench.<br/>重构为图形化采集台之前的早期命令行数据脚本与样例数据集。 |
| `v2-handoff-docs/` | `v2.0` | Unified V2 handoff documentation, task checklist, delivery checklist, and legacy v1 contract snapshots.<br/>V2 统一交接文档、任务清单、交付清单与 V1 旧版接口契约参考。 |
| `session-logs/` | `v2.0` | Sanitized DeepSeek Vibe Coding records: structured 45-turn digest (`session-digest.md`), 7 curated key prompt iterations (`prompt-iterations.md`), and the scrubbed full transcript (`session-transcript-sanitized.md`).<br/>脱敏后的 DeepSeek Vibe Coding 对话记录：45 轮结构化摘要、7 条关键提示词迭代底稿及全量脱敏原始记录。 |

---

## Sanitization Policy / 脱敏与排除原则

All archived files have been automatically scrubbed to remove historical server IPs, SSH credentials, production tokens, Basic Auth strings, and local workstation paths. Binary packaging artifacts (`.exe`, `.zip`), raw source `.docx` files, and runtime databases are excluded via `.gitignore`.

所有归档文本均已通过自动化脱敏与复核，彻底移除了历史服务器公网 IP、SSH 密码、生产口令、Basic Auth 凭据与本机路径；可执行程序、压缩包、原始 `.docx` 与运行态数据库均已通过 `.gitignore` 严格排除。
