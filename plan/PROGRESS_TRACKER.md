# EY Techathon 7.0 — Build Progress Tracker

> Master source of truth: [MASTER_PLAN.md](./MASTER_PLAN.md)
> Rule: Finish, verify, and tick off each small part before moving to the next.

## Locked Decisions (Part 0 Complete)
- **Selected Track:** `[ ] PS1  [ ] PS2  [x] PS3 (Challenge III: AI for every business)`
- **Source Pack:** `fssai_msme_v1` (illustrative reference snapshot) + `shop_est_mini_v1` (portability proof) — swappable with official organizer pack under `/packs/<pack_id>/`
- **Target Languages / Code-Mix:** `Hinglish (HI+EN) + Hindi (Devanagari) + English (IN)`
- **Speech Provider (ASR/TTS):** `local_browser_hybrid` default + pluggable `SARVAM_API_KEY` live hook
- **LLM / VLM Provider:** `local_deterministic_lexicon` default + pluggable `GEMINI_API_KEY` / `OPENAI_API_KEY` hooks
- **Project Repo Path:** `/home/antigravity/ey-techathon-msme-navigator`
- **Target Demo Format:** Live interactive local web app (FastAPI + Vite React TS + Vanilla CSS) + PDF/JSON deliverables

## Small-Part Execution Checklist
- [x] **Part 0:** Scope, track, language, provider & repo skeleton locked (`DECISIONS.md`)
- [x] **Part 1:** Pack contract, schemas, ingestion chunker, validator + `fssai_msme_v1` + `shop_est_mini_v1` proof pack
- [x] **Part 2:** Event-sourced fact store, safe AST deterministic rule engine, FSM, contradiction detector, pathway change diff
- [x] **Part 3:** Authority boundary guardrail (`NAVIGATE/REFUSE/ESCALATE`), Citation Verifier Gate, Escalation Ticket, PII redaction
- [x] **Part 4:** Pluggable Indian-language ASR/TTS adapter, WAV SNR/clipping/quiet quality gate, Indian currency/number normalizer, critical-fact read-back
- [x] **Part 5:** Vision/document quality gate (NumPy/Pillow Laplacian blur/dark/glare/res), PDF extractor, evidence span linking
- [x] **Part 6:** Pack-scoped BM25 RAG, constrained multilingual slot extractor, citation-verified plain-language explainer
- [x] **Part 7:** Voice-first accessible React + TS + Vanilla CSS UI (guided flow, read-back confirm chips, conflict resolver, pathway diff, evidence fixtures, source drawer, audit & eval tabs)
- [x] **Part 8:** Decision-ready Artifact Generator (SHA-256 signed JSON + ReportLab printable watermarked PDF + mock submission draft)
- [x] **Part 9:** Telemetry, per-stage latency tracker, INR/USD unit-economics ledger & 1K/10K/100K scaling calculator
- [x] **Part 10:** Automated eval harness (`95.5%` vs `18.2%` baseline, `100%` unseen reality test, `100%` guardrails, `0%` fabricated citations), fixtures, `FAILURE_DISCLOSURE.md`
- [x] **Part 11:** Demo script, README, ARCHITECTURE, UNIT_ECONOMICS, AUTHORITY_AND_ETHICS docs, launcher script (live browser QA in progress)

## Session Log
- `2026-12-30` — Analyzed all 3 EY Techathon 7.0 problem statement PDFs; created `MASTER_PLAN.md` and `PROGRESS_TRACKER.md`.
- `2026-12-31` — Built complete PS3 VoiceSetu MSME Navigator end-to-end (`9/9 pytest` passing, `95.5% vs 18.2%` eval, clean `tsc && vite build`).
- `2026-12-31` — Fixed all 7 audited bugs (multi-conflict PDF badge persistence, 3-way conflict tracking, persistent empty-transcript audio warnings, pack-driven portal labels eliminating `FoSCoS` leaks, `req_turnover_proof` diff mapping, immediate `PATCH` language sync, typed Edit controls + validation, negative headroom phrasing, and `S05` honest eval note). Verified `12/12 pytest`, `95.5% vs 18.2%` eval, clean `vite build`, and live zero-error browser QA.
- `2026-12-31` — **v1.1 release:** Fixed all 11 second-pass bugs (expired lease PDF false-valid bug, `water_report` word-boundary matching, matching-2nd-doc conflict wipe, ReportLab XML escaping, `LOW_CONFIDENCE` FSM confirmation gate, upload size/extension guards, safe CORS, `fact_key` validation, multi-fact diff triggers, `company`/`partner`/`only in`/litre normalizer false positives, mic `try/catch`, toast timer race, anchor link styling, and `UNMET` checklist status). Added SVG Readiness Ring, dynamic Pathway Tier Stepper, animated recording waveform, drag-and-drop Evidence Dropzone with Sharpness/Light/Glare micro-gauges, Requirements Matrix filter pills, downloadable Escalation Tickets, and PII-masked Audit JSONL export. Verified `16/16 pytest`, `95.5% vs 18.2%` eval, clean `tsc && vite build`, and zero-error live browser QA.
- `2026-12-31` — **v1.2 release:** Fixed all 8 third-pass bugs (24-bit PCM WAV unpacking, tiny PNG `NaN` blur guard, `pack_id` & `source_files` path traversal guards, SQLite explicit connection close + WAL mode + `timeout=10.0`, `extracted_fields` default `[]`, escalation ticket auto-resolve/reopen lifecycle with `ESCALATION_RESOLVED` event, missing `TOO_QUIET`/`NOISY_LOW_SNR`/`RESOLVED` CSS badges, `reqFilter`/`editingFact` reset on session switch, dynamic `total_scenarios` label, and actual audio MIME forwarding to Sarvam). Verified `17/17 pytest`, `95.5% vs 18.2%` eval, and clean `tsc && vite build` (`916ms`).
- `2026-12-31` — **v1.3 release:** Fixed all 5 fourth-pass fuzz findings (schema-driven fact type/range validation preventing HTTP 500 session bricking on `/fact` and `/resolve-conflict`, active-conflict guard on `/resolve-conflict`, end-to-end PII redaction across `create_session`, messages, `extracted_fields`, `artifact.json`, `artifact.pdf`, and pre-truncation `business_name` extraction, pack-driven language validation across `POST /sessions`, `PATCH /sessions`, `/turn`, and `/voice` + added `hi` to `shop_est_mini_v1/manifest.yaml`, and Unicode/Devanagari TTF font registration using `FreeSans` in ReportLab PDFs with `Helvetica` fallback). Verified `18/18 pytest`, `95.5% vs 18.2%` eval, Devanagari PDF round-trip (`अन्नपूर्णा मसाला & <टेस्ट>`), clean `tsc && vite build` (`871ms`), and zero-error live browser QA across `v1.2`/`v1.3` UI changes.
