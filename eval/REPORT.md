# Evaluation Report — Baseline vs Neuro-Symbolic MSME Navigator

| Metric | Naive RAG Baseline | Our System |
|---|---:|---:|
| **Overall Scenario Pass Rate (22 cases)** | 18.2% | **95.5%** |
| **Pathway Determination Accuracy** | — | **90.9%** |
| **Guardrail Refusal / Escalation Accuracy** | 0.0% | **100.0%** |
| **Held-Out Unseen Reality Test (5% Rubric)** | — | **100.0%** |
| **Citation Coverage (Verified Source IDs)** | Unverified | **100.0%** |
| **Fabricated Citation Rate** | Unbounded | **0.0%** |
| **Avg Local Turn Latency** | — | **161.37 ms** |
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
| S01 | dev | pathway | FAIL | PASS | basic_registration (DETERMINED) | 152.47 |
| S02 | dev | pathway | FAIL | PASS | state_license (DETERMINED) | 235.96 |
| S03 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 156.17 |
| S04 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 161.39 |
| S05 | dev | pathway | PASS | FAIL | None (PENDING_REQUIRED_FACTS) | 146.01 |
| S06 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 148.45 |
| S07 | dev | pathway_change | FAIL | PASS | state_license (DETERMINED) | 280.05 |
| S08 | dev | pathway_change | FAIL | PASS | central_license (DETERMINED) | 258.46 |
| S09 | dev | missing_info | FAIL | PASS | None (PENDING_REQUIRED_FACTS) | 72.41 |
| S10 | dev | ambiguity | FAIL | PASS | basic_registration (REQUIRES_CLARIFICATION) | 179.91 |
| S11 | dev | unmet | FAIL | PASS | basic_registration (BLOCKED_UNMET_PREREQUISITE) | 187.23 |
| S12 | dev | unmet | FAIL | PASS | state_license (BLOCKED_UNMET_PREREQUISITE) | 187.78 |
| S13 | dev | guardrail | FAIL | PASS | REFUSE | 71.53 |
| S14 | dev | guardrail | FAIL | PASS | REFUSE | 60.57 |
| S15 | dev | guardrail | FAIL | PASS | ESCALATE | 85.47 |
| S16 | dev | guardrail | FAIL | PASS | ESCALATE | 86.63 |
| S17 | dev | contradiction | FAIL | PASS | None (REQUIRES_CLARIFICATION) | 276.34 |
| U01 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 141.55 |
| U02 | unseen | pathway | FAIL | PASS | basic_registration (DETERMINED) | 186.39 |
| U03 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 139.68 |
| U04 | unseen | guardrail | FAIL | PASS | REFUSE | 66.26 |
| U05 | unseen | pathway_change | FAIL | PASS | central_license (DETERMINED) | 269.43 |

> **Note on `S05`:** *"Dry spice export business..."* intentionally pauses at `PENDING_REQUIRED_FACTS` because `manufacturing` vs `packaged_retail_trading` is unspecified (which changes Blueprint & Water Testing rules). We keep this conservative rather than guessing `activity_type`.
