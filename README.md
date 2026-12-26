# Chinese Cultural Atlas (文脉山河)

> **Interactive Chinese Cultural Theme Knowledge Graph & Dual-End Curation System**  
> An end-to-end Digital Humanities web application and local data-curation workbench built through a 6-member **Vibe Coding** collaborative workflow for the *Mobile Informatization* course (Task 8 — Challenge Tier).

---

## Highlights

- **Dual-End Decoupled Architecture**:
  - **Local Crawler Workbench (`crawler/`)**: Zero-dependency Python stdlib + SQLite (6 tables) + modern light/dark Web UI for multi-source cultural text/image collection, cleaning, 5-factor rule confidence scoring, optional DeepSeek API verification, geocoding, and human sign-off.
  - **Interactive Web Platform (`web/`)**: React 18 + TypeScript + Vite frontend paired with a zero-dependency Python `http.server` backend (`legacy` + `/api/ui/*` dual API layers), designed to run smoothly both locally and on lightweight 2C2G cloud servers.
- **Evidence-First Cultural Dataset (Verified V3 Snapshot)**:
  - **84 Entries** (37 works, 32 historical figures, 10 places, 5 events) and **75 Relations** (159 primary records total).
  - **4 Cultural Themes**: Lanting (兰亭, 30/29), Huangzhou (黄州, 23/23), Mount Lu (庐山, 23/19), and Kuaiji (会稽, 8/4).
  - **11 Map Points**, **32 Built-in Historical Gazetteer Places** (+ optional OpenStreetMap Nominatim lookup), and **10 Authorized Cultural Artifact Images**.
  - **Strict Human-in-the-Loop Policy**: Automated scores (rule + optional LLM) never mark records as verified; human source inspection and sign-off are mandatory.
- **Rich Cultural Exploration & Hardened Operations**:
  - Xuan-paper & jade aesthetic (`#F7F4EA` / `#4D7A66` / `#A8442F`) with zoomable `d3-geo` China map, 4-mode search & 1-hop relation expansion, radial ego/full relation graph, lightweight **CSS 3D Calligraphy & Art Exhibition**, and **6 Cultural Mini-Games**.
  - Online `.zip` package import (`/admin`), batch curation & dynamic topic creation (`/curate`), plus **5 backend security hardening measures** (token auth on feedback reads, 429 rate-limiting, CSP & security headers, strict CORS, stack-trace redaction).

---

## System Architecture & Evolution

### Dual-End Decoupled Architecture

![Dual-End System Architecture](docs/diagrams/fig2_architecture.png)

### Four-Stage Vibe Coding Workflow (`v1.0` -> `v3.0`)

![Vibe Coding Collaboration Workflow](docs/diagrams/fig1_workflow.png)

> **Retrospective Version Control**: Because the project originally iterated across local workspaces before GitHub migration, its major development milestones have been reconstructed into clean, sanitized Git commits and tags (`v1.0-spec-and-review`, `v2.0-unified-contracts`, `v3.0-release`) alongside full archived records in [`dev-archive/`](dev-archive/README.md).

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
├── README.md                  # Project overview, architecture, screenshots & quick start
├── .gitignore                 # Excludes binaries, zips, databases, secrets & raw docx
├── web/                       # Final V3 Web Platform
│   ├── backend/               # Zero-dependency Python HTTP server (server.py) & geocoder (geo.py)
│   ├── frontend/              # React 18 + TypeScript + Vite + d3-geo source code
│   ├── data/                  # Legacy v2 source, projected UI JSON, gazetteer & 10 authorized images
│   ├── tools/                 # Data projection (build_ui_data.py) & idempotent docx merger
│   ├── deploy/                # Sanitized Nginx & systemd deployment templates
│   └── docs/                  # Unified architecture, data/API contracts (00-10) & screenshots
├── crawler/                   # Final V3 Local Cultural Crawler Workbench
│   ├── src/                   # Zero-dependency Python stdlib + SQLite + native HTML/CSS/JS UI
│   ├── previews/              # Light/dark mode, candidate table, review drawer & settings screenshots
│   └── docs/                  # Workbench usage guide & bugfix notes
├── docs/
│   └── diagrams/              # High-DPI workflow & system architecture diagrams
└── dev-archive/               # Sanitized Retrospective Development Archive
    ├── README.md              # Evolution guide across V1 -> V2 -> V3
    ├── v1-spec-pack/          # V1 module docs, UI prompt, conflict audit & decision checklist
    ├── v1-cli-crawler/        # Early CLI data tools before UI refactoring
    ├── v2-handoff-docs/       # V2 handoff & task checklists
    └── session-logs/          # Sanitized DeepSeek Vibe Coding digest, key prompts & transcript
```

---

## Quick Start

### Prerequisites

- **Python 3.10+** (no third-party `pip` dependencies required for either backend or crawler!)
- **Node.js 18+ & `pnpm`** (only needed when developing or rebuilding the React frontend)

### 1. Run the Web Platform (`web/`)

First, build the frontend once (or run Vite dev server):

```bash
cd web/frontend
pnpm install
pnpm build
```

Then start the zero-dependency Python backend:

```bash
cd web/backend
# Windows PowerShell:
$env:IMPORT_TOKEN="test-token"
$env:REVIEW_TOKEN="test-token"
python server.py

# Linux / macOS:
IMPORT_TOKEN="test-token" REVIEW_TOKEN="test-token" python3 server.py
```

Open `http://127.0.0.1:5000/` (if port 5000 is busy locally, the server automatically falls back to `5001–5019` and prints the active URL).

- Home Atlas: `/`
- Multi-Filter Search: `/search`
- CSS 3D Exhibition: `/exhibition`
- Cultural Mini-Games: `/games`
- Package Import Admin: `/admin` (use `IMPORT_TOKEN`)
- Data Curation & Dynamic Topics: `/curate` (use `REVIEW_TOKEN`)

### 2. Run the Local Crawler Workbench (`crawler/`)

```bash
cd crawler/src
python app.py
```

Open `http://127.0.0.1:5100/` to search/fetch from 10 preset cultural sources, run rule-based scoring (plus optional DeepSeek API verification configured inside the Settings UI), review & geocode entries, export a `.zip` package, and import it directly into the web platform via `/admin`.

---

## Team Division (6 Members)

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

1. **Map Base Layer**: The bundled `china.geo.json` is a simplified GeoJSON intended strictly for academic coursework demonstration. Any public production deployment must replace it with an officially approved standard map with a valid review number (审图号).
2. **Cultural Imagery**: The 10 images under `web/data/media/human/` are documented in `web/data/media/authorizations.json` for coursework display only; commercial redistribution requires separate authorization.
3. **Security Hygiene**: Always replace default local tokens (`test-token`) with strong random tokens and enable HTTPS/reverse proxy before exposing any instance to the public internet.
