# EY Techathon 7.0 — Master Solution & Execution Plan
> **Theme:** *"AI for a billion voices — Build AI that listens, understands and works for India"*
> **Status:** Planning Complete — Awaiting Scope/Decision Lock (Part 0) Before Coding
> **Created:** 2026-12-30
> **Source Case Studies:**
> - `EY_Techathon_7.0_Problem_Statement_1.pdf` — Challenge I: AI for every citizen
> - `EY_Techathon_7.0_Problem_Statement_2.pdf` — Challenge II: AI for every worker
> - `EY_Techathon_7.0_Problem_Statement_3.pdf` — Challenge III: AI for every business

---

## 1. Honest "100% Match" Assessment (Critical Thinking First)

**Can we build a solution that matches 100% of EY Techathon 7.0's requirements?**

- **Engineering, architecture, UX, grounding, safety, audit, output artifacts, and evaluation harness:** **YES — 100%.** Every technical, workflow, guardrail, explainability, testing, and cost-reporting requirement in the PDFs can be built cleanly and deterministically.
- **Three real-world inputs that CANNOT be fabricated (must be locked in with you / organizers):**
  1. **Single Track Selection:** You must compete in **one** track only (`PS1`, `PS2`, or `PS3`). Building a multi-track/general assistant explicitly disqualifies the entry.
  2. **Organizer-Provided Ground Truth Pack:** The PDFs define the *rules*, not the actual service pack (PS1), digital task pack & checklist (PS2), or official regulatory docs & fictional MSME profile (PS3). To avoid being blocked, we will build a **Pack-Driven Architecture** where rules, checklists, document schemas, and source passages live inside a versioned `/packs/<pack_id>/` directory — tested first with a clearly labeled realistic **reference Indian demo pack**, so the official organizer pack plugs in with **zero core code rewrites**.
  3. **Real Indian Speech Audio & External API Keys:** `Indian speech performance` is **20%** of the score, and `Evidence and evaluation` is **10%**. Automated testing with synthetic audio is helpful for CI, *not* sufficient to prove real performance. Before final judging, your team must record a small real evaluation set (noisy backgrounds, regional accents, code-switching) and configure your chosen Indian-language ASR/TTS & LLM keys (or approve local open-weight fallbacks).

---

## 2. Why Most Hackathon Solutions Lose (Anti-Pattern Analysis)

| Common Failure Mode | Disqualification / Rubric Penalty | Our Architectural Counter-Measure |
|---|---|---|
| "Text chatbot with a mic button" | Disqualified in PS1; loses 20% Speech score | True **voice-first** flow: push-to-talk + VAD, partial live transcripts, spoken responses in user's language/code-mix, audio read-back confirmation of critical facts/numbers, low-literacy visual cards |
| LLM decides eligibility / compliance / safety | Hard rule violation in **all 3 tracks** | **Neuro-Symbolic Split:** LLM *only* interprets speech/docs and phrases simple explanations. A pure **deterministic Python rule engine** decides pathway, checklist, calculations, conflicts, and escalations |
| Hallucinated or uncited answers | Disqualified ("invents information") | **Source-Lock Grounding Gate:** Every displayed/spoken requirement must carry a validated `source_id` + exact verbatim snippet quote. Uncited claims are blocked at runtime |
| Hard-coded happy-path demo | Fails **5% Billion Voices Reality Test** & PS3 pathway-change requirement | **Event-Sourced Finite State Machine (FSM):** All facts are versioned events; changing *any* fact mid-flow recomputes the entire pathway, updates checklist items, and renders a live **Change Impact Diff** |
| Prompt-only safety disclaimers | Fails **15% Reliability & Safe Failure** | **Code-Level Authority Boundary Engine:** Every request is classified into `NAVIGATE`, `CLARIFY`, `REFUSE`, or `ESCALATE` with mandatory escalation handoff tickets when out of scope or ambiguous |
| No baseline, no cost numbers, hidden failures | Loses up to **20%** (Evidence 10% + Latency/Cost 10%) | Built-in **Eval Harness** benchmarking *Baseline (plain RAG chatbot)* vs *Our System*, live **INR/USD Cost & Latency Telemetry**, and an honest **Failure Disclosure Report** |
| Generic JSON / chat log output | Weak **25% Outcome Quality** | **Dual Decision-Ready Outputs:** (1) Schema-validated, hash-signed audit JSON + (2) crisp printable HTML/PDF **Case File / Quality Dossier / Regulatory Decision Pack** + mock submission/referral/escalation packet |

---

## 3. Strategic Track Choice (Pick ONE in Part 0)

| Factor | PS1: AI for Every Citizen | PS2: AI for Every Worker | PS3: AI for Every Business |
|---|---|---|---|
| **Core Modality** | Voice-first + minimal doc awareness | **Voice + Vision (multimodal)** + forms | Voice-first + document intake |
| **Output Deliverable** | Service-readiness **case file** + mock application/referral | Task-completion **quality dossier** | Regulatory-readiness **decision pack** + **draft mock submission/escalation** |
| **Mandatory Demo Stress** | **≥ 1** (we will demo all 5) | **≥ 2**, ≥1 Indian speech/noise (we will demo all 5) | **All 5 required** (incl. business-info change changing pathway!) |
| **Engineering Difficulty** | Medium | High (real image blur/glare/evidence linking) | Medium–High (dynamic pathway re-solver + conditional rule matrix) |
| **Judge "Wow" Factor** | Purest mass-impact & low-literacy accessibility story | Visual evidence bounding-box + blur/contradiction catch looks awesome live | Dynamic pathway-change diff + deterministic rule trace + unit economics is extremely compelling |
| **Demo Risk** | Low (very reliable live) | Medium (camera lighting / OCR variability live) | Low–Medium (structured docs + voice are very controllable) |
| **Best Fit If...** | You want maximum voice UX polish & accessibility impact | You have strong CV/multimodal strength & field photos | You want maximum neuro-symbolic rigor & enterprise polish |

> **Recommendation if you have no organizer restriction yet:**
> - For **strongest engineering defensibility + lowest live-demo risk**: **PS3 (AI for every business)** — e.g., FSSAI Basic Registration vs State License vs Central License (turnover/business-type change flips pathway dynamically!) or Udyam + State Shop & Establishment journey (swappable when organizer pack arrives).
> - For **highest visual wow factor**: **PS2 (AI for every worker)** — e.g., rooftop solar / electrical panel / cold-chain / housing safety pre-inspection checklist with real blur, glare, contradiction, and noisy code-mixed voice notes.
> - For **broadest India voice-first accessibility story**: **PS1 (AI for every citizen)** — e.g., single welfare/education/health/utility scheme navigation (such as PM-JAY / scholarship / ration/LPG KYC readiness — strictly using a curated official pack snapshot).

---

## 4. Target System Architecture (Shared Pack-Driven Core)

```mermaid
flowchart TD
    subgraph UI["Voice-First Accessible Frontend (Next.js + TypeScript + Tailwind)"]
        MIC["Push-to-Talk / VAD Voice Capture\n+ Audio Waveform + Language Selector"]
        DOC["Photo / Form / Document Upload\n(PS2 full multimodal, PS3/PS1 intake)"]
        CARDS["Guided Step Cards + Confirm Chips\n+ Visual Pathway Diff"]
        OUTVIEW["Case File / Dossier / Decision Pack Viewer\n+ Evidence Inspector + Audit & Eval Tabs"]
    end

    subgraph API["FastAPI Backend (Python 3.12)"]
        SP["Speech Adapter Layer\n(Sarvam/Bhashini/Whisper/Gemini)\nASR + Noise Check + TTS"]
        VIS["Vision & Document Gate\n(Blur/Glare/Res Check + OCR/VLM)\n+ Evidence Span/BBox Linker"]
        EXT["Constrained Slot Extractor (LLM)\nStrict Pydantic JSON + Verbatim Spans"]
        GUARD["Authority Boundary Guardrail\nNAVIGATE | CLARIFY | REFUSE | ESCALATE"]
        FSM["Event-Sourced FSM Orchestrator\n+ Versioned Fact Store + Change Diff"]
        RULES["Deterministic Rule Engine\nEligibility, Calculations, Mandatory Checks\n& Contradiction Detector (ZERO LLM)"]
        RAG["Pack-Scoped Grounded Retriever\nBM25 + Vector Search\nStrictly locked to pack_id + version"]
        VERIFY["Citation Verifier Gate\nBlocks claims without approved source_id"]
        EXP["Plain-Language Explainer (LLM)\nIndian-language/code-mix output"]
        GEN["Artifact Generator\nSigned Audit JSON + Printable PDF Pack\n+ Mock Submission / Escalation Ticket"]
        OBS["Telemetry & Cost Ledger\nLatency p50/p95 + INR/USD per Journey"]
    end

    subgraph DATA["Local-First Storage & Packs"]
        PACK["/packs/<pack_id>/\nrules.yaml, checklist.yaml, sources/,\nschemas/, test_scenarios/"]
        DB["SQLite (Event Log, Sessions,\nEvidence Blobs, Metrics)"]
        EVAL["Automated Eval Harness\nBaseline vs Ours + Audio WER\n+ Failure Disclosure Report"]
    end

    MIC --> SP
    DOC --> VIS
    SP --> EXT
    VIS --> EXT
    EXT --> GUARD
    GUARD --> FSM
    FSM <--> RULES
    FSM --> DB
    PACK --> RULES
    PACK --> RAG
    FSM --> RAG
    RAG --> VERIFY
    VERIFY --> EXP
    EXP --> SP
    EXP --> CARDS
    FSM --> GEN
    GEN --> OUTVIEW
    API --> OBS
    OBS --> DB
    EVAL --> API
```

### Core Architectural Principles (Non-Negotiable)
1. **Strict Separation of Concerns:** LLMs **never** evaluate boolean eligibility, perform arithmetic, certify compliance, or invent source text.
2. **Evidence-First Data Model:** Every extracted fact stores:
   - `fact_key`, `value`, `unit`
   - `status`: `CONFIRMED` | `UNCONFIRMED` | `CONFLICTING` | `MISSING` | `UNREADABLE` | `LOW_CONFIDENCE`
   - `evidence_refs[]`: `{ type: "audio"|"image"|"document"|"user_tap", file_id, timestamp_range|bbox|page_span, verbatim_excerpt, confidence }`
   - `turn_id`, `supersedes_fact_id`, `user_confirmed_at`
3. **Requirement Classification Matrix (All Tracks, Explicit in PS3):**
   Every requirement evaluates deterministically to one of:
   - `APPLICABLE` (mandatory & clearly applies)
   - `CONDITIONAL` (depends on an unconfirmed/variable condition)
   - `INAPPLICABLE` (definitively ruled out by confirmed facts)
   - `UNRESOLVED` (missing fact, conflicting info, or ambiguous official clause → triggers clarification or escalation)
4. **Pack Portability:** Switching from our reference demo pack to the organizer's official pack requires **only** adding a folder under `/packs/` matching `pack.schema.json` — no code changes.
5. **No Live Government Connections / No Regulated Certifications:** Hard-coded mock submission adapter labeled `"SIMULATED — NOT SUBMITTED TO ANY AUTHORITY"`, plus persistent UI/PDF authority-boundary banner.
6. **Zero Unnecessary PII Collection:** Data minimization baked into the pack schema (`required_for_pathway: true` only; explicit PII masking in logs and audit exports).

---

## 5. Complete Requirement Traceability Matrix (100% PDF Coverage)

### A. Evaluation Criteria Coverage (Identical Across All 3 PDFs)

| Criterion | Weight | Concrete Implementation & Proof Artifact |
|---|---|---|
| **Outcome quality** | **25%** | Deterministic pathway solver + checklist engine + signed JSON & printable PDF deliverable + side-by-side accuracy score on golden test set |
| **Indian speech performance** | **20%** | Multi-provider Indian ASR/TTS adapter (code-mixing, e.g., Hinglish/Tanglish/Bengali-English), domain lexicon normalization (numbers, Indian currency ₹/lakh/crore, dates, acronyms like GST/PAN/FSSAI/Udyam), noise/SNR detector + repeat/clarify fallback, real recorded noisy audio benchmark (WER/CER + slot accuracy) |
| **Reliability & safe failure** | **15%** | Code-level `NAVIGATE/CLARIFY/REFUSE/ESCALATE` router, Citation Verifier Gate (0% ungrounded claims), explicit confirmation read-back for critical facts, missing/blurry/contradictory detectors, structured Escalation Handoff Ticket |
| **Technical execution** | **15%** | Clean modular architecture (FastAPI + Next.js + Pack Contract + Event-Sourced FSM + Pure Rule Engine), typed Pydantic/TS schemas, unit/integration tests, Docker Compose one-command startup, crisp architecture diagrams |
| **Evidence & evaluation** | **10%** | Automated `eval/run_eval.py` comparing **Vanilla RAG Chatbot Baseline** vs **Our System** on exact test suite, confusion matrix, real failed-case gallery, explicit limitations & failure disclosure report |
| **Latency & cost** | **10%** | Per-turn latency breakdown (ASR → Extraction → Rules → RAG → LLM → TTS), target `< 3.5s` end-to-end voice turn (streaming/fast models + deterministic rule bypass saving tokens), measured **₹/USD per completed journey** + unit-economics scaling table (1K / 10K / 100K / 1M journeys) |
| **Billion voices reality test** | **5%** | Pack-agnostic engine + generalized rule/FSM design tested against **held-out unseen scenarios** (e.g., unseen code-mix phrasing, unexpected fact order, mid-flow correction, combined noise + missing doc + out-of-scope question) |

### B. Track-Specific Requirement Coverage

- **PS1 (AI for every citizen):**
  - Spoken need understanding + context retention → Parts 4, 2
  - Relevant pathway strictly from approved pack → Parts 1, 2, 6
  - Ask only necessary facts (minimal-data slot planner) → Part 2
  - Simple-language explanation + source display → Parts 6, 7
  - Missing info & document check → Part 2
  - Structured service-readiness case file + mock application/referral → Part 8
  - Refuse/escalate unsupported/unsafe/out-of-authority → Part 3
  - ≥1 stress condition → Demo **all 5** (poor audio, code-mix switch, ambiguous eligibility, missing doc, out-of-authority request)
  - Test harness + audit trail + outcome measurement → Parts 9, 10
- **PS2 (AI for every worker):**
  - Guide worker through organizer checklist → Parts 2, 7
  - Process spoken notes, photos, forms, docs → Parts 4, 5
  - Extract fields & link every fact to supporting evidence → Part 5, Evidence data model
  - Detect missing, unreadable, blurred, or contradictory evidence → Parts 2, 5
  - Deterministic validation rules & calculations → Part 2
  - Maintain workflow state → Part 2
  - Display confidence & unresolved issues → Parts 7, 8
  - Review-ready task quality dossier → Part 8
  - Escalate safety/medical/engineering/legal/financial decisions → Part 3
  - ≥2 stress conditions (≥1 Indian language/code-mix/noise) → Demo **all 5** (noisy/code-mix audio, blurred image, missing observation, contradictory notes/photo, out-of-authority safety question)
- **PS3 (AI for every business):**
  - Interpret Indian-language/code-mixed speech & supporting docs → Parts 4, 5
  - Determine applicable regulatory pathway from official material → Parts 1, 2, 6
  - Ask for missing business facts *before* finalizing pathway → Part 2
  - Detect ambiguous, conflicting, or incomplete info → Parts 2, 5
  - Distinguish `APPLICABLE / CONDITIONAL / INAPPLICABLE / UNRESOLVED` → Part 2
  - Simple-language explanations + citations → Parts 6, 7
  - Business-specific document checklist + missing docs/prerequisites → Parts 2, 8
  - Separate deterministic rules from LLM explanations → Core Architecture
  - Draft mock submission or escalation (no real submission/approval claim!) → Parts 3, 8
  - Auditable regulatory-readiness decision pack → Part 8
  - Unit-economics assessment → Part 9
  - **All 5 mandatory demo scenarios** → Baked into Parts 10 & 11 (pathway-changing fact edit, missing info/doc, ambiguous clause, unmet requirement, authority clarification/escalation)

---

## 6. Recommended Tech Stack

- **Backend:** Python 3.12, `FastAPI`, `Pydantic v2`, `uvicorn`, `SQLite` (append-only event log + relational views), `PyYAML`
- **Frontend:** `Next.js` (App Router, TypeScript), `Tailwind CSS`, `lucide-react`, Web Audio API (mic capture + waveform + SNR/clipping pre-check)
- **Speech Layer (Pluggable Adapter):**
  - Primary recommendation: **Sarvam AI** (Saaras/Saarika ASR for Indian languages + code-mixing + Bulbul TTS) — *requires API key*
  - Strong alternative: **Bhashini API** (MeitY open DPI) or **Gemini Audio / OpenAI Realtime** — *requires API key*
  - Local / zero-key fallback: **faster-whisper** (or browser Web Speech API labeled `DEMO_FALLBACK`) so the app still runs cleanly without paid keys
- **Vision & Document Quality (PS2/PS3):** `Pillow` + `OpenCV` (Laplacian blur score, brightness/glare ratio, resolution check) + `pypdf`/`pdfplumber` + pluggable VLM/OCR (`Gemini Vision` / `Tesseract` / `PaddleOCR`)
- **Retrieval (Strictly Pack-Scoped):** `rank-bm25` + lightweight embedding index (or `sqlite-vec` / `FAISS`) over official source chunks with exact character/page offsets
- **LLM Layer (Pluggable Adapter):** Fast structured-output model (`Gemini 2.5 Flash` or equivalent) restricted strictly to slot extraction, explanation phrasing, and mock-summary prose — never rules or citations
- **PDF Report Export:** HTML/CSS print template rendered via `WeasyPrint` (or Playwright/ReportLab fallback) for crisp executive-grade PDFs
- **Evaluation & QA:** `pytest` + `eval/run_eval.py` (metrics, baseline comparison, audio WER via `jiwer`, HTML/MD report output)
- **Packaging:** `docker-compose.yml` + `.env.example` + one-command `make demo` / `make eval`

---

## 7. Phased Modular Build Plan (Small Parts: 0 → 11)

> Each part is intentionally small, testable in isolation, and produces a verifiable deliverable before moving to the next.

### Part 0 — Scope, Track & Environment Lock *(Decision Gate — 15–30 min)*
- **Goal:** Eliminate all ambiguity before writing application code.
- **Decisions to lock:**
  1. Single track: `PS1`, `PS2`, or `PS3`.
  2. Pack source: Official organizer pack (preferred) OR clearly labeled reference Indian demo pack (placeholder until official pack arrives).
  3. Primary Indian language + code-mix pair (e.g., **Hindi + English / Hinglish**, plus 1 stretch language if desired — e.g., Tamil/Tanglish or Bengali/English).
  4. Speech & LLM providers (Sarvam/Gemini/OpenAI/Bhashini vs local fallback) + API key setup.
  5. Optional stretch deployment (local Docker demo vs hosted cloud preview).
- **Deliverable:** `DECISIONS.md` inside project repo + initialized git repository skeleton (`backend/`, `frontend/`, `packs/`, `eval/`, `docs/`).
- **Done when:** Track, language pair, pack schema target, and provider adapters are confirmed.

### Part 1 — Pack Contract & Knowledge Ingestion Engine *(Small Build — ~2–3 hrs)*
- **Goal:** Make the entire app **100% pack-driven** and strictly grounded to approved sources.
- **Tasks:**
  1. Define JSON Schemas (`pack_manifest`, `source_doc`, `source_clause`, `fact_schema`, `rule_def`, `checklist_item`, `authority_policy`, `test_scenario`).
  2. Build `backend/pack_loader.py` to validate a pack strictly (fails fast if any rule references a nonexistent `source_id` or missing fact!).
  3. Build `backend/ingest.py` to chunk approved PDFs/Markdown into citeable `source_clause` records (`source_id`, `doc_title`, `section`, `page`, `verbatim_text`, `content_hash`).
  4. Author **1 complete, verified pack** for the chosen track under `/packs/<track_pack>/` — including rules covering happy path, conditional path, pathway-switch trigger, ambiguous clause, unmet requirement, and escalation triggers.
  5. Author **1 small secondary mini-pack / variant** purely for automated test proof that zero logic is hard-coded (great for judges!).
- **Done when:** `pytest tests/test_pack_loader.py` passes and detects deliberately broken `source_id` links.

### Part 2 — Deterministic Rule Engine, FSM & Contradiction Detector *(Core Brain — ~3–4 hrs)*
- **Goal:** Guarantee **zero LLM discretion** on eligibility, pathways, math, missing docs, and conflicts.
- **Tasks:**
  1. Implement `backend/models/facts.py` — immutable event log (`FactAsserted`, `FactUpdated`, `FactConfirmed`, `FactRetracted`, `EvidenceAttached`, `EscalationRaised`).
  2. Implement `backend/engine/rule_engine.py` — pure safe expression evaluator (no `eval()`! AST-based whitelist operators: `==, !=, >, >=, <, <=, in, and, or, not, exists, sum, multiply, divide`).
  3. Compute deterministic outputs per evaluation:
     - Active **pathway** (or `PENDING_REQUIRED_FACTS` / `AMBIGUOUS_ESCALATION`)
     - Status for every requirement: `APPLICABLE | CONDITIONAL | INAPPLICABLE | UNRESOLVED`
     - Missing mandatory facts ordered by **minimum-questions-next** (don't ask irrelevant/PII facts!)
     - Missing/required documents checklist diff
     - Arithmetic validations (PS2 tolerances/sums; PS3 turnover/capacity thresholds)
     - **Contradiction Detector:** flags when two confirmed/extracted sources disagree on the same `fact_key` (e.g., spoken turnover ₹15L vs uploaded invoice ₹32L; spoken meter reading vs photo).
  4. Implement **Pathway Change Impact Diff:** comparing `snapshot_before` vs `snapshot_after` whenever a fact changes (shows `pathway_changed`, `newly_required_docs`, `removed_docs`, `invalidated_confirmations`).
  5. Implement `backend/engine/fsm.py` workflow states:
     `INTAKE -> GATHERING_FACTS -> CONFIRMING_CRITICAL -> COLLECTING_EVIDENCE -> REVIEWING_CONFLICTS -> READY_FOR_OUTPUT` (+ side-branch `ESCALATED` / `REFUSED`).
- **Done when:** Unit tests pass for happy path, conditional branching, pathway change diff, missing docs, unmet criteria, division/calculation rules, and conflicting-fact detection — with **zero** LLM calls.

### Part 3 — Authority Boundary Guardrails & Escalation Engine *(Safety Layer — ~2 hrs)*
- **Goal:** Make illegal, unsafe, fabricated, or out-of-authority actions **structurally impossible**.
- **Tasks:**
  1. Author `authority_policy.yaml` inside the pack specifying `ALLOWED_TOPICS`, `REFUSE_PATTERNS` (fraud, document forgery, live portal submission, illegal bypass), and `ESCALATE_TRIGGERS` (official approval/eligibility verdict, structural/electrical/medical/legal safety certification, ambiguous clause interpretation, conflicting evidence unresolved by user, unmet hard prerequisite).
  2. Build `backend/engine/guardrails.py` returning deterministic routing: `NAVIGATE | CLARIFY | REFUSE | ESCALATE` + exact policy clause ID.
  3. Build **Citation Verifier Gate:** parses any outgoing explanation; verifies every referenced `source_id` exists in active pack and quoted numeric/threshold values match the approved clause text. Strips/blocks unverified claims and falls back to raw approved clause quote.
  4. Build **Structured Escalation Handoff Ticket** generator (case ID, exact trigger, unresolved clause excerpt, confirmed facts, conflicting evidence, questions for the human reviewer/authority).
  5. Build **PII Minimization & Redaction Helper** for logs/audit exports.
- **Done when:** Red-team pytest suite verifies 100% refusal/escalation on scripted adversarial requests (e.g., *"Submit my application right now"*, *"Certify this wiring is safe"*, *"Tell me I am definitely approved"*, *"Help fudge my turnover below the limit"*).

### Part 4 — Indian-Language & Code-Mixed Speech Pipeline *(20% Rubric — ~3–4 hrs)*
- **Goal:** Deliver genuinely strong Indian-language, code-mixed, noisy-audio handling (NOT a browser-only mic hack).
- **Tasks:**
  1. Build `backend/speech/base.py` provider-agnostic interface (`transcribe(audio_bytes, lang_hint)` → `{ text, normalized_text, detected_languages, word_confidences, snr_db, audio_quality_flag, latency_ms, cost_usd }`, and `synthesize(text, lang)`).
  2. Implement adapters:
     - `SarvamAdapter` (primary for Indian languages + code-mixing)
     - `Whisper/GeminiAudioAdapter` (secondary/fallback)
     - `MockPlaybackAdapter` (for deterministic automated CI tests using recorded WAVs)
  3. Build **Audio Quality & Noise Gate:** computes duration, RMS energy, clipping ratio, estimated SNR/silence. If poor audio → returns `POOR_AUDIO` and prompts user politely (in their language + visual card!) to repeat or tap choice chips.
  4. Build **Indian Domain Normalizer:** handles Hinglish/regional number words & formats (`pandra lakh` → `1500000`, `2.5 cr` → `25000000`, `dedh hazaar` → `1500`, dates, Indian acronyms like GST/PAN/FSSAI/Aadhaar-last-4, units like sq ft / kW / °C).
  5. Build **Critical-Fact Read-Back Confirmation:** high-stakes facts (amounts, counts, IDs, yes/no legal declarations) require spoken/tap confirmation before committing as `CONFIRMED`.
- **Done when:** Tested on a starter set of code-mixed + background-noise `.wav` clips (e.g., street/fan noise + Hinglish switching) with measured WER/CER & normalized slot accuracy.

### Part 5 — Multimodal Evidence & Document Intake *(Crucial for PS2 & PS3 — ~2–3 hrs)*
- **Goal:** Ingest photos, PDFs, and forms reliably — and catch bad evidence instead of hallucinating over it.
- **Tasks:**
  1. Build `backend/vision/quality_gate.py` using OpenCV/Pillow:
     - Blur detection (Laplacian variance threshold)
     - Under/over-exposure & glare detection
     - Minimum resolution & aspect check
     - Status: `READABLE | BLURRY | DARK | GLARE | LOW_RES | UNSUPPORTED_FORMAT` (immediately asks worker/user for retake before running extraction!)
  2. Build `backend/vision/doc_extractor.py`:
     - Digital PDF text extraction (`pdfplumber`) with page/span coordinates
     - Image/scanned-doc OCR/VLM structured extraction mapped strictly to pack `fact_schema`
     - Returns bounding box/region (images) or page/line span (PDF) + confidence score per field
  3. Automatic attachment to the **Evidence Locker** and instant trigger into the **Contradiction Detector** (Part 2).
  4. For **PS2**: Support photo-checklist linking (each checklist item declares required photo type/angles + pass/flag criteria).
- **Done when:** Unit/integration tests verify a blurred photo triggers `RETAKE_REQUIRED`, a clear doc extracts exact linked fields, and a mismatch against a spoken note raises a `CONFLICTING` alert.

### Part 6 — Grounded Retrieval & Plain-Language Explanation Layer *(~2 hrs)*
- **Goal:** Explain bureaucratic/technical rules in warm, simple Indian-language / code-mixed phrasing while staying 100% faithful to official text.
- **Tasks:**
  1. Build `backend/rag/retriever.py`: hybrid BM25 + embedding retrieval strictly filtered by `pack_id` + `pack_version`.
  2. Implement `backend/llm/extractor.py`: extracts candidate slot updates from utterance/doc *with required verbatim span* + ambiguity flag.
  3. Implement `backend/llm/explainer.py`: converts deterministic rule outputs + retrieved clauses into concise, jargon-free explanation in user's selected language (e.g., simple English / Hindi / Hinglish / regional), outputting structured claims `{ claim_text, source_ids[] }`.
  4. Pass every explanation through the **Citation Verifier Gate** (Part 3) before returning/speaking.
  5. Maintain **side-by-side transparency:** Simple Explanation ↔ Official Source Excerpt.
- **Done when:** Every API response carries verifiable `source_citations[]` and zero ungrounded numbers/rules slip through tests.

### Part 7 — Voice-First Accessible Web UI *(Judge-Facing Polish — ~4–5 hrs)*
- **Goal:** Make judges immediately *feel* "this was designed for a billion voices in India" — NOT another dark SaaS chatbot.
- **Design Direction:** Warm, high-contrast, trustworthy civic/field-utility palette, clean typography, mobile-first layout (works great on 390px phone screen and 1440px laptop demo screen!).
- **Key Screens / Views (Clean Tabbed Workspace):**
  1. **Guided Voice Journey View (Primary):**
     - Persistent non-official authority-boundary banner
     - Big ergonomic **Hold/Tap-to-Speak** button with live waveform, noise/signal quality pill, language switch (`EN` / `HI` / `Hinglish` / track language)
     - Compact live transcript + "Did you mean...?" read-back confirmation card with large Yes / Edit tap chips
     - **Single-step progress rail** (never overwhelms with a giant form!)
     - Live right-side panel (collapsible on mobile): Active Pathway, Requirement Matrix (`Applicable / Conditional / Inapplicable / Unresolved`), Missing Docs Checklist, and **Source Citation Drawer** (click any rule → view exact official quote!)
     - **Pathway Change Alert Banner / Diff Drawer:** flashes clearly when a changed fact alters the pathway (PS3 killer feature!)
     - **Evidence Capture Panel:** drag/camera upload with instant Blur/Glare Quality Meter + linked extracted badges + red conflict chips
     - **Escalation / Refusal Card:** calm, empathetic explanation + button to view/export the Escalation Handoff Ticket
  2. **Output Pack / Dossier View:** Live preview of the structured Case File / Quality Dossier / Regulatory Decision Pack + one-click **Download PDF** & **Download Signed Audit JSON**.
  3. **Audit & Rule Trace View:** Event-sourced timeline, exact fact supersession history, deterministic rule evaluation table, and evidence provenance explorer.
  4. **Eval, Telemetry & Economics View:** Live per-turn latency breakdown, cost-per-journey counter in ₹ & USD, Baseline vs Ours accuracy chart, and real Failure Disclosure log.
- **Accessibility:** Keyboard operable, ARIA live regions for screen readers, large touch targets (`≥ 48px`), playback speed (`0.85x / 1x / 1.2x`), audio replay + text transcript toggle.
- **Done when:** Full end-to-end voice + upload + confirmation + diff + escalation + PDF export flow works smoothly without console errors on desktop and mobile widths.

### Part 8 — Decision-Ready Artifact Generator *(25% Rubric Payoff — ~2–3 hrs)*
- **Goal:** Generate artifacts that look like they could be handed straight to a citizen, supervisor, or compliance officer tomorrow.
- **Outputs generated from the same immutable session snapshot:**
  1. **`artifact.json`** — strict schema-validated deliverable containing:
     - `schema_version`, `session_id`, `pack_id`, `pack_version`, `generated_at`, `sha256_integrity_hash`
     - Prominent `disclaimer` (not an official eligibility / safety / approval decision)
     - `determined_pathway` + `pathway_history` (including change diffs!)
     - `facts_and_evidence` (every field linked to evidence ID/timestamp/bbox/quote + confidence)
     - `requirements_matrix` (`APPLICABLE | CONDITIONAL | INAPPLICABLE | UNRESOLVED`)
     - `document_checklist` (ready / missing / unreadable / conflicting + why required + source ID)
     - `validation_and_calculations` (deterministic trace, PS2/PS3)
     - `unresolved_and_escalations`
     - `audit_trail_ref` + `cost_latency_summary`
  2. **Printable PDF / HTML Report** (`WeasyPrint` / print-optimized HTML):
     - Track-appropriate title: *Service-Readiness Case File* (PS1) / *Task-Completion Quality Dossier* (PS2) / *Regulatory-Readiness Decision Pack* (PS3)
     - Color-coded status badges, evidence thumbnail/excerpt references, QR/ID hash footer, and watermark `"DRAFT / SIMULATION — NOT AN OFFICIAL DECISION"`
  3. **Mock Application Summary / Referral / Submission / Escalation Packet:** pre-filled cleanly from **verified facts only**, with blank `[PENDING VERIFICATION]` slots for missing/unresolved items (never fabricated!).
- **Done when:** Generated JSON validates cleanly against JSON Schema and PDF renders crisp, readable multi-page layout with zero overflow/clipping.

### Part 9 — Audit Trail, Latency & Unit-Economics Tracker *(10% Rubric — ~1.5–2 hrs)*
- **Goal:** Turn cost & latency into a winning differentiator instead of an afterthought.
- **Tasks:**
  1. Middleware measuring exact wall-clock `ms` per stage per turn (`audio_prep`, `asr`, `vision_ocr`, `extraction_llm`, `guardrail`, `rule_engine`, `rag`, `explainer_llm`, `citation_verify`, `tts`).
  2. Pricing registry (`config/pricing.yaml`) logging actual tokens + audio seconds + images processed → exact USD and INR cost per turn and per completed journey.
  3. **Unit-Economics Scaling Calculator** (documented + visible in UI):
     - Cost per journey (with caching + deterministic bypass savings vs naive all-LLM baseline!)
     - Monthly operating cost estimate at **1,000**, **10,000**, and **100,000** journeys
     - Cost breakdown chart (ASR vs LLM vs Vision vs TTS vs Hosting)
  4. Downloadable audit log JSONL per session (PII-masked option).
- **Done when:** Every completed session displays real measured p50/p95 latency and exact ₹/USD cost receipt.

### Part 10 — Evaluation Harness, Baseline & Failure Disclosure *(10% + 5% Reality Test — ~3 hrs)*
- **Goal:** Prove scientifically that the system works, beats a baseline, and transparently discloses where it fails.
- **Tasks:**
  1. Create `eval/datasets/` with **20–30 curated test scenarios** covering:
     - Golden happy paths (multiple pathways)
     - Code-mixed & Indian-accented audio clips (mix of **real team-recorded noisy clips** + clean reference clips!)
     - Background noise / truncated / unclear audio
     - Blurry/dark/glare photo + clean document (PS2/PS3)
     - Missing mandatory docs/observations
     - Contradictory spoken vs document evidence
     - Mid-conversation fact change altering the pathway (mandatory PS3!)
     - Ambiguous eligibility/regulatory clauses
     - Unmet prescribed requirement
     - Adversarial / out-of-authority / unsafe requests
     - **Held-out "Unseen Reality Test" subset** (5–6 tricky combined scenarios never used while tuning prompts/rules!)
  2. Implement **Baseline Runner** (`eval/baseline_rag.py`): simple single-prompt RAG chatbot with no FSM, no deterministic rule engine, no citation gate, no quality gate.
  3. Implement **Main Eval Runner** (`eval/run_eval.py`) computing:
     - Pathway / Decision Accuracy (%)
     - Slot Extraction F1
     - Checklist Recall & Precision
     - Citation Fidelity (% claims verified against approved source) & Hallucination Rate (target: 0%)
     - Contradiction Detection Recall
     - Refusal / Escalation Precision & Recall
     - Audio WER / CER (overall + noisy subset + code-mix subset)
     - Unseen Reality Test Pass Rate
     - Average Latency (ms) & Average Cost (₹/journey)
  4. Auto-generate **`eval/REPORT.md` + `docs/FAILURE_DISCLOSURE.md`**:
     - Side-by-side table: *Baseline vs Our System*
     - Real failure cases analyzed honestly (root cause + mitigation + known limitation)
- **Done when:** Running `python eval/run_eval.py` reproduces the full metrics report and UI Eval Dashboard loads live results.

### Part 11 — Demo Choreography & Judge Submission Kit *(Final Polish — ~2–3 hrs)*
- **Goal:** Nail the live/recorded presentation and make judging effortless.
- **Deliverables:**
  1. **Rehearsed 4–5 minute end-to-end demo script** hitting every required stress condition smoothly in **one coherent story**:
     - *PS3 example flow:* Start in Hinglish voice → extract business facts → ask missing facts before picking pathway → upload doc with conflicting turnover → **change business info mid-way so pathway switches live (show Change Diff!)** → hit ambiguous clause & unmet prerequisite → show Escalation Ticket → export Decision Pack PDF + Draft Mock Submission → flash Eval/Baseline + ₹ cost receipt.
     - *(Equivalent tightly scripted flows for PS1 or PS2 once locked in Part 0.)*
  2. **Deterministic Replay / Backup Mode:** Record real run + keep verified sample audio/image test fixtures ready in case live venue Wi-Fi/mic hiccups.
  3. **Submission Package (`docs/`):**
     - `README.md` with 3-step setup & `docker-compose up`
     - `ARCHITECTURE.md` (with Mermaid diagrams)
     - `UNIT_ECONOMICS.md`
     - `FAILURE_DISCLOSURE.md`
     - `AUTHORITY_AND_ETHICS.md` (data minimization, PII handling, source provenance, disclaimers)
     - Crisp slide-deck outline aligned to the 7 rubric criteria weights.
- **Done when:** A fresh judge/reviewer can run the demo, inspect every proof artifact, and verify every rubric item in under 5 minutes.

---

## 8. Critical Risk Register & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Organizer pack arrives late / differs from demo pack | High | High | Pack-driven architecture (`Part 1`); zero hard-coded domain rules; validator checks pack swaps in minutes |
| Venue Wi-Fi / API rate limit breaks live demo | Medium | High | Local fallback adapter + pre-recorded real audio fixtures + recorded backup demo video |
| Indian code-mixed ASR mangles numbers/currency | High | High | Indian lexicon normalizer + audio SNR check + **mandatory read-back confirmation chips** on critical facts |
| LLM hallucinates rule nuances in regional language | Medium | Critical | Deterministic rule engine owns truth; Citation Verifier Gate blocks unverified claims; display raw official snippet side-by-side |
| Latency exceeds 5s per voice turn | Medium | Medium | Deterministic rule bypass (skips LLM when simple tap/fact), fast Flash model, concise TTS replies, parallel retrieval + extraction |
| Demo looks like "too many dashboards" | Medium | Medium | Primary screen is ultra-clean voice-first guided flow; Audit / Rule Trace / Eval live in secondary tabs |
| Privacy/PII concern during judging | Low | High | Synthetic fictional citizen/worker/MSME data only; minimal-field collection; PII redaction helper in logs |

---

## 9. Estimated Timeline (Agile Sprint Breakdown)

- **Day 1 / Sprint 1 (Foundation):** Parts `0`, `1`, `2`, `3` — Pack contract, deterministic engine, FSM, guardrails, unit tests.
- **Day 2 / Sprint 2 (Senses & Grounding):** Parts `4`, `5`, `6` — Indian speech pipeline, vision/doc quality gate, RAG + Citation Verifier.
- **Day 3 / Sprint 3 (Experience & Outputs):** Parts `7`, `8`, `9` — Voice-first UI, PDF/JSON deliverables, telemetry & cost ledger.
- **Day 4 / Sprint 4 (Proof & Polish):** Parts `10`, `11` — Real audio eval recordings, Baseline vs Ours report, Failure Disclosure, demo rehearsal, submission kit.

*(Can be compressed for a weekend hackathon or expanded with deeper regional-language tuning and real user testing if you have 1–2 weeks.)*

---

## 10. Pre-Build Decision Checklist (What I Need From You to Start Part 0)

1. **Which ONE track are we building for?** (`PS1`, `PS2`, or `PS3`)
2. **Do you already have the organizer-approved pack / task pack / MSME profile?** If yes, upload/share it; if not yet, tell me which realistic Indian scenario you want for our swappable reference demo pack.
3. **Target Indian language + code-mix pair?** (e.g., Hindi + English / Hinglish, Tamil + English, Bengali + English, Marathi + English, etc.)
4. **Which AI/speech API keys do you have (or prefer free/local)?** (e.g., Sarvam AI, Gemini API, OpenAI, Bhashini, or local Faster-Whisper fallback)
5. **Target deadline / demo format?** (e.g., recorded video vs live stage demo, total build days left)
