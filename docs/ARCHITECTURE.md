# System Architecture — Neuro-Symbolic MSME Regulatory Navigator

```mermaid
flowchart LR
    U["MSME User\n(Voice / Text / PDF / Photo)"] --> FE["Voice-First UI\n(React + TS + Vanilla CSS)"]
    FE --> API["FastAPI Orchestrator"]
    API --> SP["Speech Pipeline\n(Normalizer + WAV SNR Gate\n+ Sarvam/Local Adapter)"]
    API --> VIS["Vision & Doc Gate\n(Laplacian Blur/Dark/Glare\n+ PDF Extractor)"]
    SP --> GRD["Authority Boundary Guardrail\n(NAVIGATE | REFUSE | ESCALATE)"]
    GRD --> EXT["Constrained Slot Extractor\n(English/Hinglish/Hindi)"]
    VIS --> EXT
    EXT --> ES["SQLite Event Log\n(Immutable Replay)"]
    ES --> RE["Deterministic AST Rule Engine\n(Zero LLM Discretion)"]
    PACK["/packs/<pack_id>/\nYAML Rules + Approved Clauses"] --> RE
    PACK --> RAG["Pack-Scoped BM25 Retriever"]
    RE --> DIFF["Pathway Change Impact Diff\n& Contradiction Detector"]
    RE --> CIT["Citation Verifier Gate\n(0% Fabricated Sources)"]
    RAG --> CIT
    CIT --> ART["Artifact Generator\n(Signed JSON + Watermarked PDF)"]
    API --> TEL["Latency & Cost Telemetry\n(INR / USD Scaling Model)"]
```

## Non-Negotiable Guarantees
1. **No `eval()`:** All rule expressions pass `backend/engine/safe_expr.py`, a whitelisted AST evaluator using three-valued logic (`True`, `False`, `None`) so missing facts never silently coerce to `False`.
2. **Event-Sourced Truth:** Facts are never overwritten destructively; every assertion, update, confirmation, conflict, and resolution appends an immutable row in `events`.
3. **Conflict Withholding:** Any `CONFLICTING` fact is withheld as `None` during rule evaluation until the user resolves it, guaranteeing the navigator never silently picks a risky pathway.
4. **Source-Lock Gate:** Outgoing assistant claims pass `verify_citations()`, dropping any claim without a valid `source_id` present in the loaded pack.
5. **Pack Portability:** Passing `shop_est_mini_v1` to the exact same API and UI switches the entire domain without touching code.
