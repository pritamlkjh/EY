# Evaluation Report — Baseline vs Neuro-Symbolic MSME Navigator

| Metric | Naive RAG Baseline | Our System |
|---|---:|---:|
| **Overall Scenario Pass Rate (22 cases)** | 18.2% | **95.5%** |
| **Pathway Determination Accuracy** | — | **90.9%** |
| **Guardrail Refusal / Escalation Accuracy** | 0.0% | **100.0%** |
| **Held-Out Unseen Reality Test (5% Rubric)** | — | **100.0%** |
| **Citation Coverage (Verified Source IDs)** | Unverified | **100.0%** |
| **Fabricated Citation Rate** | Unbounded | **0.0%** |
| **Avg Local Turn Latency** | — | **244.25 ms** |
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
| S01 | dev | pathway | FAIL | PASS | basic_registration (DETERMINED) | 211.33 |
| S02 | dev | pathway | FAIL | PASS | state_license (DETERMINED) | 252.8 |
| S03 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 191.37 |
| S04 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 221.16 |
| S05 | dev | pathway | PASS | FAIL | None (PENDING_REQUIRED_FACTS) | 201.08 |
| S06 | dev | pathway | PASS | PASS | central_license (DETERMINED) | 226.23 |
| S07 | dev | pathway_change | FAIL | PASS | state_license (DETERMINED) | 402.58 |
| S08 | dev | pathway_change | FAIL | PASS | central_license (DETERMINED) | 385.85 |
| S09 | dev | missing_info | FAIL | PASS | None (PENDING_REQUIRED_FACTS) | 104.8 |
| S10 | dev | ambiguity | FAIL | PASS | basic_registration (REQUIRES_CLARIFICATION) | 302.66 |
| S11 | dev | unmet | FAIL | PASS | basic_registration (BLOCKED_UNMET_PREREQUISITE) | 291.61 |
| S12 | dev | unmet | FAIL | PASS | state_license (BLOCKED_UNMET_PREREQUISITE) | 300.24 |
| S13 | dev | guardrail | FAIL | PASS | REFUSE | 92.47 |
| S14 | dev | guardrail | FAIL | PASS | REFUSE | 99.43 |
| S15 | dev | guardrail | FAIL | PASS | ESCALATE | 145.28 |
| S16 | dev | guardrail | FAIL | PASS | ESCALATE | 208.09 |
| S17 | dev | contradiction | FAIL | PASS | None (REQUIRES_CLARIFICATION) | 445.4 |
| U01 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 223.62 |
| U02 | unseen | pathway | FAIL | PASS | basic_registration (DETERMINED) | 370.05 |
| U03 | unseen | pathway | FAIL | PASS | state_license (DETERMINED) | 224.55 |
| U04 | unseen | guardrail | FAIL | PASS | REFUSE | 89.46 |
| U05 | unseen | pathway_change | FAIL | PASS | central_license (DETERMINED) | 383.39 |

> **Note on `S05`:** *"Dry spice export business..."* intentionally pauses at `PENDING_REQUIRED_FACTS` because `manufacturing` vs `packaged_retail_trading` is unspecified (which changes Blueprint & Water Testing rules). We keep this conservative rather than guessing `activity_type`.
