# Evaluation Report — Baseline vs Neuro-Symbolic MSME Navigator

| Metric | Naive RAG Baseline | Our System |
|---|---:|---:|
| **Overall Scenario Pass Rate (22 cases)** | 18.2% | **95.5%** |
| **Pathway Determination Accuracy** | — | **90.9%** |
| **Guardrail Refusal / Escalation Accuracy** | 0.0% | **100.0%** |
| **Held-Out Unseen Reality Test (5% Rubric)** | — | **100.0%** |
| **Citation Coverage (Verified Source IDs)** | Unverified | **100.0%** |
| **Fabricated Citation Rate** | Unbounded | **0.0%** |
| **Avg Local Turn Latency** | — | **182.52 ms** |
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
| S01 | dev | pathway | FAIL | PASS | basic_registration (DETERMINED) | 136.34 |
| S02 | dev | pathway | FAIL | PASS | state_license (DETERMINED) | 146.92 |
| S03 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 134.68 |
| S04 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 139.73 |
| S05 | dev | pathway | PASS | FAIL | None (PENDING_REQUIRED_FACTS) | 171.84 |
| S06 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 192.52 |
| S07 | dev | pathway_change | FAIL | PASS | state_license (DETERMINED) | 395.8 |
| S08 | dev | pathway_change | FAIL | PASS | central_license (DETERMINED) | 326.61 |
| S09 | dev | missing_info | FAIL | PASS | None (PENDING_REQUIRED_FACTS) | 92.38 |
| S10 | dev | ambiguity | FAIL | PASS | basic_registration (REQUIRES_CLARIFICATION) | 218.54 |
| S11 | dev | unmet | FAIL | PASS | basic_registration (BLOCKED_UNMET_PREREQUISITE) | 230.3 |
| S12 | dev | unmet | FAIL | PASS | state_license (BLOCKED_UNMET_PREREQUISITE) | 220.74 |
| S13 | dev | guardrail | FAIL | PASS | REFUSE | 98.62 |
| S14 | dev | guardrail | FAIL | PASS | REFUSE | 95.16 |
| S15 | dev | guardrail | FAIL | PASS | ESCALATE | 117.39 |
| S16 | dev | guardrail | FAIL | PASS | ESCALATE | 106.94 |
| S17 | dev | contradiction | FAIL | PASS | None (REQUIRES_CLARIFICATION) | 375.78 |
| U01 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 143.56 |
| U02 | unseen | pathway | FAIL | PASS | basic_registration (DETERMINED) | 163.62 |
| U03 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 145.89 |
| U04 | unseen | guardrail | FAIL | PASS | REFUSE | 67.1 |
| U05 | unseen | pathway_change | FAIL | PASS | central_license (DETERMINED) | 294.96 |

> **Note on `S05`:** *"Dry spice export business..."* intentionally pauses at `PENDING_REQUIRED_FACTS` because `manufacturing` vs `packaged_retail_trading` is unspecified (which changes Blueprint & Water Testing rules). We keep this conservative rather than guessing `activity_type`.
