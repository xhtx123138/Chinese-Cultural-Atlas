Topic 8 - Cultural Theme Map: full delivery package v3
==========================================================

Who: team lead (hand this to Codex to build the site)
Date: 2026-10-18
Files: 55
Disk: about 825 KB

Why the file names are English only:
  Windows built-in unzip reads UTF-8 names as GBK and garbles Chinese
  file names. Everything on disk is ASCII; the CONTENT is still Chinese.

----------------------------------------------------------
1. What is inside
----------------------------------------------------------
project/     the other team's doc package (kept as-is)
  AGENTS.md                Codex ground rules
  docs/                    interface contract, backend, data, frontend,
                           deploy, test
  backend/data.json        their seed data (18 nodes / 14 edges)

handoff/     our deliverables
  docs/for-codex.md        READ THIS FIRST (the task for Codex)
  docs/data-dictionary.md  fields, import checks, sidecar JSON formats
  docs/contract-changes.md what differs from the original docs (must read)
  docs/topics-400.json     the 400-place registry
  docs/topics-400.md       same, human readable

  data/data-3topics.json   3 topics / 70 nodes / 68 edges (importable today)
  data/data-tiers-6topics.json  6 topics / 32 / 27 (demo)
  data/data-huanghelou.json     single topic / 5 / 4

  tools/                   the data toolchain (offline; do NOT merge into
                           backend). Run: python run.py selftest
  samples/                 real samples of verify.json, review-queue.json,
                           media.json


----------------------------------------------------------
2. Read in this order
----------------------------------------------------------
1. this file
2. handoff/docs/contract-changes.md   (what is different)
3. handoff/docs/for-codex.md          (hand to Codex)
4. project/AGENTS.md -> project/docs/INTERFACE_CONTRACT.md -> backend.md

----------------------------------------------------------
3. Three things to know before handing to Codex
----------------------------------------------------------
1. The data is a FIRST DRAFT: 0 records reviewed, 24% of edges carry a
   verifiable quote, 75% of those quotes pass re-check. Do not treat it
   as accepted.
2. IDs are 4 digits now, matching the original contract. Switch to 5
   digits only when expanding to 400 topics (one regex change).
3. status "待核对" is shown in the UI as "not reviewed". Do not add new
   enum values; change the label only.

----------------------------------------------------------
4. Acceptance (ask Codex to show you)
----------------------------------------------------------
python import_data.py --file handoff/data/data-3topics.json --dry-run
python import_data.py --file handoff/data/data-3topics.json
curl "127.0.0.1:5000/api/graph?topic=兰亭"
open browser, type 兰亭 -> graph renders (>=26 nodes / >=27 edges)
click any edge -> panel shows the quote

----------------------------------------------------------
5. Do not
----------------------------------------------------------
- do not edit data-*.json content (ask the data owner first)
- do not merge handoff/tools into backend/
- do not add new status values
- do not call an LLM to generate data
