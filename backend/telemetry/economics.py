from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml


def load_pricing(pricing_path: Path | str = "config/pricing.yaml") -> dict[str, Any]:
    path = Path(pricing_path)
    if not path.exists():
        return {
            "currency_usd_to_inr": 86.5,
            "providers": {
                "local": {"infra_amortized_per_journey_usd": 0.0012},
                "sarvam_saaras_bulbul": {"asr_per_minute_usd": 0.0058, "tts_per_1k_chars_usd": 0.0173},
                "gemini_2_5_flash": {"llm_input_per_1m_tokens_usd": 0.15, "llm_output_per_1m_tokens_usd": 0.60, "vision_per_image_usd": 0.0005},
                "baseline_all_llm_cloud": {
                    "asr_per_minute_usd": 0.006, "tts_per_1k_chars_usd": 0.015,
                    "llm_input_per_1m_tokens_usd": 0.50, "llm_output_per_1m_tokens_usd": 1.50,
                    "vision_per_image_usd": 0.0025, "avg_tokens_per_turn_in": 3800,
                    "avg_tokens_per_turn_out": 450, "avg_turns_per_journey": 9,
                    "infra_amortized_per_journey_usd": 0.0025,
                },
            },
            "cloud_projection_profile": {
                "avg_audio_minutes_per_journey": 2.4, "avg_tts_chars_per_journey": 1450,
                "avg_llm_input_tokens_per_journey": 6200, "avg_llm_output_tokens_per_journey": 1100,
                "avg_images_per_journey": 2.0, "infra_amortized_per_journey_usd": 0.0012,
            },
        }
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def compute_unit_economics(pricing_path: Path | str = "config/pricing.yaml") -> dict[str, Any]:
    data = load_pricing(pricing_path)
    fx = float(data.get("currency_usd_to_inr", 86.5))
    sarvam = data["providers"]["sarvam_saaras_bulbul"]
    gem = data["providers"]["gemini_2_5_flash"]
    prof = data["cloud_projection_profile"]
    base = data["providers"]["baseline_all_llm_cloud"]

    asr_usd = prof["avg_audio_minutes_per_journey"] * sarvam["asr_per_minute_usd"]
    tts_usd = (prof["avg_tts_chars_per_journey"] / 1000.0) * sarvam["tts_per_1k_chars_usd"]
    llm_in_usd = (prof["avg_llm_input_tokens_per_journey"] / 1_000_000.0) * gem["llm_input_per_1m_tokens_usd"]
    llm_out_usd = (prof["avg_llm_output_tokens_per_journey"] / 1_000_000.0) * gem["llm_output_per_1m_tokens_usd"]
    vision_usd = prof["avg_images_per_journey"] * gem["vision_per_image_usd"]
    infra_usd = prof["infra_amortized_per_journey_usd"]
    hybrid_total_usd = asr_usd + tts_usd + llm_in_usd + llm_out_usd + vision_usd + infra_usd

    base_asr = prof["avg_audio_minutes_per_journey"] * base["asr_per_minute_usd"]
    base_tts = (prof["avg_tts_chars_per_journey"] / 1000.0) * base["tts_per_1k_chars_usd"]
    base_llm_in = ((base["avg_tokens_per_turn_in"] * base["avg_turns_per_journey"]) / 1_000_000.0) * base["llm_input_per_1m_tokens_usd"]
    base_llm_out = ((base["avg_tokens_per_turn_out"] * base["avg_turns_per_journey"]) / 1_000_000.0) * base["llm_output_per_1m_tokens_usd"]
    base_vision = prof["avg_images_per_journey"] * base["vision_per_image_usd"]
    base_total_usd = base_asr + base_tts + base_llm_in + base_llm_out + base_vision + base["infra_amortized_per_journey_usd"]

    savings_pct = ((base_total_usd - hybrid_total_usd) / max(base_total_usd, 1e-9)) * 100.0

    scales = []
    for vol in (1_000, 10_000, 100_000):
        scales.append(
            {
                "journeys": vol,
                "hybrid_usd": round(hybrid_total_usd * vol, 2),
                "hybrid_inr": round(hybrid_total_usd * fx * vol, 2),
                "baseline_usd": round(base_total_usd * vol, 2),
                "baseline_inr": round(base_total_usd * fx * vol, 2),
                "local_infra_only_inr": round(infra_usd * fx * vol, 2),
            }
        )

    return {
        "usd_to_inr": fx,
        "as_of_date": data.get("as_of_date", ""),
        "disclaimer": data.get("disclaimer", ""),
        "hybrid_per_journey": {
            "total_usd": round(hybrid_total_usd, 5),
            "total_inr": round(hybrid_total_usd * fx, 2),
            "breakdown_inr": {
                "asr_indian_speech": round(asr_usd * fx, 2),
                "tts_voice_reply": round(tts_usd * fx, 2),
                "llm_extraction_explain": round((llm_in_usd + llm_out_usd) * fx, 2),
                "vision_doc_intake": round(vision_usd * fx, 2),
                "infra_db_hosting": round(infra_usd * fx, 2),
            },
        },
        "baseline_all_llm_per_journey": {
            "total_usd": round(base_total_usd, 5),
            "total_inr": round(base_total_usd * fx, 2),
        },
        "savings_vs_baseline_pct": round(savings_pct, 1),
        "scaling_table": scales,
    }


def summarize_session_telemetry(rows: list[dict[str, Any]], pricing_path: Path | str = "config/pricing.yaml") -> dict[str, Any]:
    if not rows:
        return {
            "turns": 0,
            "p50_ms": 0.0,
            "p95_ms": 0.0,
            "avg_ms": 0.0,
            "total_cost_usd": 0.0,
            "total_cost_inr": 0.0,
            "avg_stage_ms": {},
            "unit_economics": compute_unit_economics(pricing_path),
        }

    totals = sorted(float(r["total_ms"]) for r in rows)
    n = len(totals)
    p50 = totals[int(0.5 * (n - 1))]
    p95 = totals[int(0.95 * (n - 1))]
    stage_sums: dict[str, float] = {}
    stage_counts: dict[str, int] = {}
    for r in rows:
        for k, v in r.get("stage_ms", {}).items():
            stage_sums[k] = stage_sums.get(k, 0.0) + float(v)
            stage_counts[k] = stage_counts.get(k, 0) + 1

    return {
        "turns": n,
        "p50_ms": round(p50, 1),
        "p95_ms": round(p95, 1),
        "avg_ms": round(sum(totals) / n, 1),
        "total_cost_usd": round(sum(float(r["cost_usd"]) for r in rows), 6),
        "total_cost_inr": round(sum(float(r["cost_inr"]) for r in rows), 4),
        "avg_stage_ms": {k: round(stage_sums[k] / stage_counts[k], 1) for k in sorted(stage_sums)},
        "unit_economics": compute_unit_economics(pricing_path),
    }
