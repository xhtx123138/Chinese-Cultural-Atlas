# Development Archive (`dev-archive/`)

<p align="center">
  <strong>English</strong> | <a href="README.zh-CN.md">简体中文</a>
</p>

This directory preserves the sanitized engineering evolution of **Chinese Cultural Atlas**, originally developed through a multi-member Vibe Coding workflow before formal Git version control was adopted. Key milestones have also been reconstructed into annotated Git tags (`v1.0-spec-and-review` -> `v2.0-unified-contracts` -> `v3.0-release`).

## Directory Guide

| Path | Milestone | Contents |
| :--- | :---: | :--- |
| `v1-spec-pack/` | `v1.0` | Initial multi-module specifications, UI design prompt (`ui-design-prompt.md`), conflict audit report (`conflict-audit-report.md`), and decision checklist (`decision-checklist.md`). |
| `v1-cli-crawler/` | `v1.0` | Early CLI data pipeline and sample datasets prior to refactoring into the standalone Web UI workbench. |
| `v2-handoff-docs/` | `v2.0` | Unified V2 handoff documentation, task checklist, delivery checklist, and legacy v1 contract snapshots. |
| `session-logs/` | `v2.0` | Sanitized DeepSeek Vibe Coding records: structured 45-turn digest (`session-digest.md`), 7 curated key prompt iterations (`prompt-iterations.md`), and the scrubbed full transcript (`session-transcript-sanitized.md`). |

## Sanitization Policy

All archived files have been automatically scrubbed to remove historical server IPs, SSH credentials, production tokens, Basic Auth strings, and local workstation paths. Binary packaging artifacts (`.exe`, `.zip`), raw source `.docx` files, and runtime databases are excluded via `.gitignore`.
