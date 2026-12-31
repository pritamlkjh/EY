# EY Techathon 7.0 (PS3) — Voice-First MSME Regulatory Navigator

> **Theme:** *"AI for a billion voices — Build AI that listens, understands and works for India"*
> **Track:** **Challenge III — AI for every business** (FSSAI Registration & Licensing Journey, swappable pack architecture)
> **Boundary:** *Simulation & navigation only — never submits to a live government portal, never certifies compliance, and never grants official approvals.*

## Key Differentiators
1. **Strict Neuro-Symbolic Split:** LLMs/lexicons only extract candidate slots and phrase explanations. A **pure deterministic Python AST rule engine** (`backend/engine/rule_engine.py`) owns pathways, calculations, `APPLICABLE / CONDITIONAL / INAPPLICABLE / UNRESOLVED` matrices, unmet prerequisites, and contradiction detection.
2. **Pack-Driven Portability:** All clauses, rules, checklists, fact schemas, and authority policies live under `/packs/<pack_id>/`. Includes:
   - `packs/fssai_msme_v1/` — FSSAI Food Business Registration & Licensing (illustrative reference snapshot)
   - `packs/shop_est_mini_v1/` — Minimal Shops & Establishments pack (automated portability proof)
3. **Source-Lock Citation Gate:** Every claim is verified against approved `source_id`s in the active pack (**0.0% fabricated citations**).
4. **Live Pathway Change Impact Diff:** Editing a business fact or resolving a spoken-vs-document conflict recomputes the pathway (`Basic Form A ↔ State Form B ↔ Central Form B`) and displays added/removed requirements live.
5. **Indian Speech & Document Quality Gates:** Hinglish/Hindi/English currency normalizer (`pandra lakh`, `2.5 cr`, `dedh lakh`), WAV SNR/clipping/quiet audio analyzer, and NumPy/Pillow Laplacian blur/darkness/glare gate rejecting unreadable photos before extraction.
6. **Zero-Key Local First + Live Provider Hooks:** Runs 100% locally out of the box (`LOCAL_ENGINE` transparently badged), with pluggable `.env` hooks for `SARVAM_API_KEY`, `GEMINI_API_KEY`, and `OPENAI_API_KEY`.

## Quick Start (3 Steps)

### 1. Backend (FastAPI)
```bash
cd /home/antigravity/ey-techathon-msme-navigator
.venv/bin/python scripts/generate_fixtures.py   # optional: regenerate demo PDF/PNG/WAV fixtures
.venv/bin/python -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend (Vite + React + TypeScript)
```bash
cd /home/antigravity/ey-techathon-msme-navigator/frontend
npm run dev
```

### 3. Tests & Evaluation Harness
```bash
cd /home/antigravity/ey-techathon-msme-navigator
.venv/bin/python -m pytest -v
.venv/bin/python eval/run_eval.py
```

## Latest Evaluation Snapshot
- **Overall Scenario Pass Rate (22 cases):** **95.5%** vs **18.2%** naive stateless RAG baseline
- **Guardrail Refusal / Escalation Accuracy:** **100.0%**
- **Held-Out Unseen Reality Test (5% rubric):** **100.0%**
- **Citation Coverage:** **100.0%** | **Fabricated Citations:** **0.0%**
- **Projected Hybrid Cloud Cost / Journey:** **₹3.70** vs **₹5.78** baseline (**36.0% savings**)

See `eval/REPORT.md`, `docs/FAILURE_DISCLOSURE.md`, `docs/ARCHITECTURE.md`, `docs/UNIT_ECONOMICS.md`, and `docs/DEMO_SCRIPT.md` for full evidence.
