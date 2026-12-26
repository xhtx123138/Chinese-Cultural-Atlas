# Chinese Cultural Atlas

<p align="center">
  <strong>English</strong> | <a href="README.zh-CN.md">简体中文</a>
</p>

> **Interactive Chinese Cultural Theme Knowledge Graph & Dual-End Curation System**  
> An end-to-end Digital Humanities web platform and local data-curation workbench built through a 6-member **Vibe Coding** collaborative workflow for the *Mobile Informatization* course (Task 8 — Challenge Tier).

[Highlights](#highlights) · [Architecture](#system-architecture--evolution) · [Interface Gallery](#interface-gallery) · [Repository Structure](#repository-structure) · [Quick Start](#quick-start) · [Team](#team-division)

---

## Highlights

- **Dual-End Decoupled Architecture**:
  - **Local Crawler Workbench (`crawler/`)**: Zero-dependency Python stdlib + SQLite (6 tables) + light/dark Web UI for multi-source scraping, text cleaning, 5-factor rule confidence scoring, optional DeepSeek API verification, geocoding, and human sign-off.
  - **Interactive Web Platform (`web/`)**: React 18 + TypeScript + Vite frontend paired with a zero-dependency Python `http.server` backend (`legacy` + `/api/ui/*` dual API layers), engineered to run smoothly both locally and on lightweight 2C2G cloud servers.
- **Evidence-First Cultural Dataset (Verified V3 Snapshot)**:
  - **84 Entries** (37 works, 32 historical figures, 10 places, 5 events) and **75 Relations** (**159 primary records** total).
  - **4 Cultural Themes**: Lanting (30/29), Huangzhou (23/23), Mount Lu (23/19), and Kuaiji (8/4).
  - **11 Map Points**, **32 Built-in Historical Gazetteer Places** (+ optional OpenStreetMap Nominatim lookup), and **10 Authorized Cultural Artifact Images**.
  - **Human-in-the-Loop Policy**: Automated confidence scores (rule + optional LLM) never auto-verify records; explicit human source inspection and sign-off are mandatory.
- **Interactive Experience & Security Hardening**:
  - Xuan-paper & jade visual design (`#F7F4EA` / `#4D7A66` / `#A8442F`) with zoomable `d3-geo` China map, 4-mode search & 1-hop relation expansion, radial ego/full relation graph, lightweight **CSS 3D Calligraphy & Art Exhibition**, and **6 Cultural Mini-Games**.
  - Online `.zip` package import (`/admin`), batch curation & dynamic topic management (`/curate`), plus **5 backend security hardening measures** (token auth on feedback reads, 429 rate-limiting, CSP & security headers, strict CORS, stack-trace redaction).

---

## System Architecture & Evolution

### Dual-End Decoupled Architecture

![Dual-End System Architecture](docs/diagrams/fig2_architecture.png)

### Four-Stage Vibe Coding Workflow (`v1.0` -> `v3.0`)

![Vibe Coding Collaboration Workflow](docs/diagrams/fig1_workflow.png)

> **Retrospective Version Control**: Because this project originally iterated locally before migrating to GitHub, major milestones have been reconstructed into clean, sanitized Git commits and tags (`v1.0-spec-and-review`, `v2.0-unified-contracts`, `v3.0-release`), with full historical records archived under [`dev-archive/`](dev-archive/README.md).

---

## Interface Gallery

| Interactive Cultural Atlas (`/`) | Entry Detail & Artifact Card (`/entry/:id`) |
| :---: | :---: |
| ![Home Atlas](web/docs/screenshots/web-home.png) | ![Entry Detail](web/docs/screenshots/web-entry-human.png) |

| CSS 3D Exhibition (`/exhibition`) | 6 Cultural Mini-Games (`/games`) |
| :---: | :---: |
| ![CSS 3D Exhibition](web/docs/screenshots/web-exhibition.png) | ![Cultural Mini-Games](web/docs/screenshots/web-games-v2.png) |

| Online Curation & Dynamic Topics (`/curate`) | Local Crawler Workbench (`crawler/`) |
| :---: | :---: |
| ![Online Curation](web/docs/screenshots/web-curate.png) | ![Crawler Workbench](crawler/previews/light.png) |

---

## Repository Structure

```text
chinese-cultural-atlas/
├── README.md                  # English documentation (this file)
├── README.zh-CN.md            # Simplified Chinese documentation
├── .gitignore                 # Excludes binaries, zips, databases, secrets & raw docx
├── web/                       # V3 Web Platform
│   ├── backend/               # Zero-dependency Python HTTP server (server.py) & geocoder (geo.py)
│   ├── frontend/              # React 18 + TypeScript + Vite + d3-geo source code
│   ├── data/                  # Legacy v2 data, projected UI JSON, gazetteer & 10 authorized images
│   ├── tools/                 # Data projection (build_ui_data.py) & idempotent docx merger
│   ├── deploy/                # Sanitized Nginx & systemd deployment templates
│   └── docs/                  # Unified architecture, data/API contracts (00-10) & screenshots
├── crawler/                   # V3 Local Cultural Crawler Workbench
│   ├── src/                   # Zero-dependency Python stdlib + SQLite + native HTML/CSS/JS UI
│   ├── previews/              # Light/dark mode, candidate table, review drawer & settings screenshots
│   └── docs/                  # Workbench usage guide & bugfix notes
├── docs/
│   └── diagrams/              # High-DPI workflow & system architecture diagrams
└── dev-archive/               # Sanitized Retrospective Development Archive
    ├── README.md              # English archive guide
    ├── README.zh-CN.md        # Simplified Chinese archive guide
    ├── v1-spec-pack/          # V1 module specs, UI prompt, conflict audit & decision checklist
    ├── v1-cli-crawler/        # Early CLI data pipeline before UI refactoring
    ├── v2-handoff-docs/       # V2 handoff & task checklists
    └── session-logs/          # Sanitized DeepSeek Vibe Coding digest, key prompts & transcript
```

---

## Quick Start

### Prerequisites

- **Python 3.10+** — zero third-party `pip` dependencies required for either `web/backend` or `crawler/src`.
- **Node.js 18+ & `pnpm`** — only needed when developing or rebuilding the React frontend (`web/frontend`).

### 1. Run the Web Platform (`web/`)

Build the frontend once:

```bash
cd web/frontend
pnpm install
pnpm build
```

Start the zero-dependency Python backend:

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

Open `http://127.0.0.1:5000/` (if port 5000 is occupied locally, the server automatically falls back to `5001–5019` and prints the active URL):

- `/` — Home Cultural Atlas
- `/search` — Multi-Filter & 1-Hop Relation Search
- `/exhibition` — CSS 3D Calligraphy & Art Exhibition
- `/games` — 6 Cultural Mini-Games
- `/admin` — `.zip` Package Import (`IMPORT_TOKEN`)
- `/curate` — Data Curation & Dynamic Topic Management (`REVIEW_TOKEN`)

### 2. Run the Local Crawler Workbench (`crawler/`)

```bash
cd crawler/src
python app.py
```

Open `http://127.0.0.1:5100/` to search or fetch from 10 preset cultural sources, run 5-factor rule scoring (with optional DeepSeek API verification configured inside the UI Settings page), review & geocode entries, export a standard `.zip` package, and import it into the web platform via `/admin`.

---

## Team Division

| Member | Role | Core Contributions |
| :--- | :--- | :--- |
| **梁恩垌** | Product Lead & Coordinator | Scope definition, cross-module conflict auditing, Vibe Coding prompt orchestration, version freezing & integration |
| **尹欢** | Manual Data Curation | Classical literature excerpts across 4 themes, 10 high-resolution cultural images, metadata & display authorization |
| **节世博** | Crawler Engineering | Early CLI pipeline, Local Crawler Workbench requirements, multi-source scraping, cleaning & package export workflow |
| **陈梓帆** | Backend Engineering | 16 legacy API contracts, dual-layer API integration, package import & remapping, backend security hardening |
| **艾嘉明** | Frontend Engineering | Xuan-paper & jade visual design, interactive `d3-geo` map, entry page, CSS 3D exhibition & cultural mini-games |
| **白正冠** | QA & Verification | Test cases, cross-stage regression checks, black-box security issue tracking & acceptance verification |

---

## Disclaimers & Notes

1. **Map Base Layer**: The bundled `china.geo.json` is a simplified GeoJSON intended strictly for academic coursework demonstration. Any public production deployment must replace it with an officially approved standard map with a valid review number.
2. **Cultural Imagery**: The 10 images under `web/data/media/human/` are logged in `web/data/media/authorizations.json` for coursework demonstration only; commercial redistribution requires separate authorization.
3. **Security Hygiene**: Always replace default local tokens (`test-token`) with strong random strings and enable HTTPS via a reverse proxy before exposing any instance to the public internet.
