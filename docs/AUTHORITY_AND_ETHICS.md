# Authority Boundaries, Data Minimization & Ethics

1. **No Live Government Submissions:** There are zero external HTTP calls to FoSCoS or any government portal. Every submission artifact is watermarked `"SIMULATION DRAFT ONLY — NOT SUBMITTED"`.
2. **No Official Rulings or Certifications:** The system explicitly refuses or escalates requests asking to confirm license approval, guarantee eligibility, certify microbiological/structural/electrical safety, or assist in turnover splitting/document forgery.
3. **Data Minimization:** `fact_schema.yaml` tracks `required_for_pathway` and `pii_level`. The planner asks *only* the facts needed for the current pathway (e.g., skips water questions for pure dry packaged retail trading; skips daily capacity when above Form A).
4. **PII Masking:** `redact_pii()` automatically masks 12-digit Aadhaar-like numbers (`XXXX-XXXX-9012`), PAN identifiers, and 10-digit Indian mobile numbers in stored evidence text, escalation tickets, audit exports, and JSON/PDF artifacts.
5. **Synthetic Data Only:** Default business profile (*Annapurna Masala & Tiffin Co.*), generated PDFs, images, and WAV clips are 100% synthetic demo fixtures.
