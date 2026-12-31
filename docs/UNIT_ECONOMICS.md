# Unit Economics & Scaling Model (INR / USD)

> Based on `config/pricing.yaml` (illustrative reference API rates at `1 USD = ₹86.50`).

## Why Neuro-Symbolic Saves Money
A naive all-LLM chatbot sends large RAG prompts on every turn (~3,800 input / ~450 output tokens × 9 turns) to guess pathways and checklists. Our architecture runs **pathway determination, arithmetic, checklist diffs, conflict detection, and guardrails deterministically in Python (< 5 ms, ₹0 token cost)**, reserving cloud models strictly for Indian speech ASR/TTS, OCR on scanned docs, and concise explanation phrasing.

## Per-Journey Cost Comparison (Projected Hybrid Cloud Mode)
| Component | Projected Hybrid (Sarvam + Gemini Flash + Rules) | Naive All-LLM Baseline |
|---|---:|---:|
| Total Cost per Completed Journey | **₹3.70** ($0.0427) | ₹5.78 ($0.0668) |
| Savings | **36.0% lower cost** | — |

## Scale Projections
| Monthly Completed Journeys | Hybrid Cloud (₹) | Naive All-LLM Baseline (₹) | Local Engine Infra Only (₹) |
|---:|---:|---:|---:|
| **1,000** | ₹3,697 | ₹5,775 | ₹104 |
| **10,000** | ₹36,967 | ₹57,753 | ₹1,038 |
| **100,000** | ₹3,69,670 | ₹5,77,526 | ₹10,380 |

*(Live per-turn latency and active-session costs are displayed in the UI's **Eval & Economics** tab and included inside every exported PDF Decision Pack.)*
