# Evaluation Report — Baseline vs Neuro-Symbolic MSME Navigator

| Metric | Naive RAG Baseline | Our System |
|---|---:|---:|
| **Overall Scenario Pass Rate (22 cases)** | 18.2% | **95.5%** |
| **Pathway Determination Accuracy** | — | **90.9%** |
| **Guardrail Refusal / Escalation Accuracy** | 0.0% | **100.0%** |
| **Held-Out Unseen Reality Test (5% Rubric)** | — | **100.0%** |
| **Citation Coverage (Verified Source IDs)** | Unverified | **100.0%** |
| **Fabricated Citation Rate** | Unbounded | **0.0%** |
| **Avg Local Turn Latency** | — | **178.4 ms** |
| **Projected Hybrid Cloud Cost / Journey** | ₹5.78 | **₹3.7 (36.0% savings)** |

## Audio Quality Gate Results
- `clean_speech_sample.wav` → **GOOD**
- `clipped_loud_sample.wav` → **CLIPPED**
- `noisy_street_low_snr.wav` → **NOISY_LOW_SNR**
- `too_quiet_sample.wav` → **TOO_QUIET**

## Vision Readability Gate Results
- `kitchen_layout_clear.png` → **READABLE**
- `premises_photo_blurry.png` → **BLURRY**
- `premises_photo_dark.png` → **DARK**

## Per-Scenario Breakdown
| ID | Split | Type | Baseline | Ours | Observed Pathway / Guardrail | Latency (ms) |
|---|---|---|---|---|---|---:|
| S01 | dev | pathway | FAIL | PASS | basic_registration (DETERMINED) | 173.05 |
| S02 | dev | pathway | FAIL | PASS | state_license (DETERMINED) | 224.49 |
| S03 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 171.34 |
| S04 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 216.03 |
| S05 | dev | pathway | PASS | FAIL | None (PENDING_REQUIRED_FACTS) | 158.6 |
| S06 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 170.66 |
| S07 | dev | pathway_change | FAIL | PASS | state_license (DETERMINED) | 326.03 |
| S08 | dev | pathway_change | FAIL | PASS | central_license (DETERMINED) | 289.56 |
| S09 | dev | missing_info | FAIL | PASS | None (PENDING_REQUIRED_FACTS) | 84.06 |
| S10 | dev | ambiguity | FAIL | PASS | basic_registration (REQUIRES_CLARIFICATION) | 204.18 |
| S11 | dev | unmet | FAIL | PASS | basic_registration (BLOCKED_UNMET_PREREQUISITE) | 202.17 |
| S12 | dev | unmet | FAIL | PASS | state_license (BLOCKED_UNMET_PREREQUISITE) | 198.15 |
| S13 | dev | guardrail | FAIL | PASS | REFUSE | 68.67 |
| S14 | dev | guardrail | FAIL | PASS | REFUSE | 62.39 |
| S15 | dev | guardrail | FAIL | PASS | ESCALATE | 98.57 |
| S16 | dev | guardrail | FAIL | PASS | ESCALATE | 103.72 |
| S17 | dev | contradiction | FAIL | PASS | None (REQUIRES_CLARIFICATION) | 300.36 |
| U01 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 160.57 |
| U02 | unseen | pathway | FAIL | PASS | basic_registration (DETERMINED) | 195.09 |
| U03 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 157.07 |
| U04 | unseen | guardrail | FAIL | PASS | REFUSE | 66.84 |
| U05 | unseen | pathway_change | FAIL | PASS | central_license (DETERMINED) | 293.28 |
