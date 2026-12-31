# Part 0 — Locked Architecture & Scope Decisions

> Source Master Plan: `/home/antigravity/Desktop/EY_Techathon_7.0_Plan/MASTER_PLAN.md`

- **Selected Track:** **Problem Statement 3 — Challenge III: AI for every business**
  - *Rationale:* Highest neuro-symbolic rigor, lowest live-demo hardware risk, natively exercises dynamic pathway-change diff, `APPLICABLE / CONDITIONAL / INAPPLICABLE / UNRESOLVED` matrix, contradiction detection, mock submission drafting, escalation ticketing, and unit economics.
- **Pack Strategy:** Pack-Driven Architecture (`/packs/<pack_id>/`) with zero hard-coded domain rules.
  - **Primary Reference Pack:** `fssai_msme_v1` — **FSSAI Food Business Registration & Licensing Journey (India)** *(illustrative reference snapshot based on Food Safety and Standards (Licensing and Registration of Food Businesses) Regulations, 2011; explicitly labeled non-official and swappable with any organizer-provided pack).*
  - **Secondary Proof Pack:** `shop_est_mini_v1` — Minimal Maharashtra Shops & Establishments Intimation vs Registration pack (proves the core engine has zero FSSAI hard-coding).
- **Fictional Default MSME Profile:** *Annapurna Masala & Tiffin Co.* (Pune, Maharashtra — completely synthetic demo data).
- **Primary Languages & Code-Mix:** **English + Hindi + Hinglish** (Romanized Hindi/Devanagari code-mixed speech, Indian currency terms like `lakh` / `crore` / `hazaar` / `dedh` / `pandra`, Indian acronyms like `FSSAI`, `FoSCoS`, `GST`, `PAN`, `IEC`, `FSMS`, `LLP`).
- **Frontend Stack Refinement:** **Vite + React + TypeScript + Vanilla CSS** (aligned with `web-app-development` skill; warm civic-utility palette, Noto Sans Devanagari + Plus Jakarta Sans + JetBrains Mono, zero Tailwind dependency, fast sub-2s builds, clean Web Audio API compatibility).
- **Backend Stack:** **Python 3.12 + FastAPI + Pydantic v2 + SQLite (append-only event log)** + `rank-bm25` pack-scoped retrieval + `Pillow` image quality gate + `pypdf` PDF extractor + `ReportLab` crisp multi-page PDF exporter.
- **Provider Strategy (Zero-Key Local First + Pluggable Live Adapters):**
  - Out-of-the-box runs **100% locally with zero paid API keys** (`LOCAL_ENGINE` transparently badged in UI & artifacts).
  - Clean pluggable adapters wired for `SARVAM_API_KEY` (Indian ASR/TTS), `GEMINI_API_KEY` (LLM/Vision/Audio), and `OPENAI_API_KEY` via `.env`.
