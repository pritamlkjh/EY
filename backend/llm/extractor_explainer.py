from __future__ import annotations

import os
import re
from typing import Any

from backend.guardrails.boundary import verify_citations
from backend.models.facts import EvaluationSnapshot
from backend.models.pack import LoadedPack
from backend.speech.normalizer import normalize_indian_text, parse_indian_amounts, parse_small_integer

NEGATION_WORDS = ["nahi", "nahin", "no", "not", "without", "bina", "never", "don't", "do not", "doesn't", "नहीं", "नही", "ना", "zero"]
CHANGE_MARKERS = ["actually", "now", "updated", "changed", "ab ", "badh kar", "badhkar", "ho gaya", "gaya", "next month", "shift", "correction", "sorry", "change"]


def _is_negated_near(text: str, pos: int, window: int = 28) -> bool:
    before_raw = text[max(0, pos - window) : pos]
    after_raw = text[pos : pos + window + 18]
    # Stop at clause delimiters so ", no e-commerce" never negates "export"
    before = re.split(r"[,.;]", before_raw)[-1]
    after = re.split(r"[,.;]", after_raw)[0]
    return any(
        re.search(rf"\b{re.escape(w)}\b", before) or re.search(rf"\b{re.escape(w)}\b", after)
        for w in NEGATION_WORDS
    )


def _has_update_intent(text: str) -> bool:
    low = text.lower()
    return any(marker in low for marker in CHANGE_MARKERS)


def extract_slots_local(
    text: str, pack: LoadedPack, last_asked_fact: str | None = None
) -> list[dict[str, Any]]:
    """
    Constrained multilingual (English + Hinglish + Hindi) slot extractor.
    Returns candidate facts strictly validated against pack fact_schema,
    with verbatim span, confidence, and update/ambiguity hints.
    """
    norm = normalize_indian_text(text)
    low = norm.lower()
    update_intent = _has_update_intent(low)
    allowed_keys = set(pack.fact_map().keys())
    candidates: list[dict[str, Any]] = []

    def add(key: str, value: Any, span: str, conf: float = 0.9, ambiguous: bool = False) -> None:
        if key not in allowed_keys:
            return
        candidates.append(
            {
                "fact_key": key,
                "value": value,
                "verbatim_span": span.strip()[:160],
                "confidence": round(conf, 2),
                "is_update": update_intent,
                "ambiguous": ambiguous,
            }
        )

    # Generic numeric pack support (e.g., shop_est_mini_v1 worker_count)
    if "worker_count" in allowed_keys and (
        last_asked_fact == "worker_count" or any(w in low for w in ["worker", "employee", "staff", "karmchari", "log"])
    ):
        num = parse_small_integer(low)
        if num is not None:
            add("worker_count", num, norm, 0.92)

    # FSSAI & general MSME fields
    # 1. Turnover (INR)
    if "annual_turnover_inr" in allowed_keys:
        amounts = parse_indian_amounts(norm)
        if amounts and (
            last_asked_fact == "annual_turnover_inr"
            or any(k in low for k in ["turnover", "sales", "revenue", "bechte", "kama", "rs", "inr", "lakh", "lac", "crore", "cr", "लाख", "करोड़"])
        ):
            # If user says "from 8 lakh to 25 lakh", take the LAST mentioned amount
            chosen = amounts[-1]
            is_amb = any(w in low for w in ["maybe", "approx range", "around", "lagbhag", "shayad", "between", "ya "])
            # Detect range e.g. "10 to 15 lakh"
            if len(amounts) >= 2 and any(r in low for r in ["between", "to", "se"]) and not update_intent:
                is_amb = True
            add(
                "annual_turnover_inr",
                int(chosen["value"]),
                str(chosen["span"]),
                0.76 if is_amb else 0.93,
                ambiguous=is_amb,
            )

    # 2. Activity type
    if "activity_type" in allowed_keys:
        if any(k in low for k in ["repack", "re-pack", "white label", "blend", "mix repack", "mixed"]):
            add("activity_type", "mixed_repack_blend", norm, 0.88)
        elif any(k in low for k in ["cloud kitchen", "tiffin", "dark kitchen", "home kitchen", "delivery kitchen", "क्लाउड किचन"]):
            add("activity_type", "cloud_kitchen", norm, 0.92)
        elif any(k in low for k in ["catering", "caterer", "banquet", "कैटरिंग"]):
            add("activity_type", "catering", norm, 0.92)
        elif any(k in low for k in ["manufactur", "factory", "plant", "masala", "bakery", "snacks", "process", "banate", "उत्पादन", "मैन्युफैक्चर"]):
            add("activity_type", "manufacturing", norm, 0.91)
        elif any(k in low for k in ["packaged retail", "dry retail", "trading", "kirana", "grocery store", "distributor", "retail shop", "resell"]):
            add("activity_type", "packaged_retail_trading", norm, 0.9)

    # 3. Entity type (avoid 'not a company' and 'delivery partner' false positives)
    if "entity_type" in allowed_keys:
        if any(k in low for k in ["proprietor", "sole owner", "sole proprietor", "individual", "apna khud", "single owner", "प्रोप्राइटर"]):
            add("entity_type", "proprietorship", norm, 0.93)
        elif re.search(r"\b(private limited|pvt\.?\s*ltd\.?|प्राइवेट लिमिटेड)\b", low) or (
            re.search(r"\bcompany\b", low) and not _is_negated_near(low, low.find("company"))
        ):
            add("entity_type", "pvt_ltd", norm, 0.94)
        elif re.search(r"\b(llp|limited liability partnership|limited liability)\b", low):
            add("entity_type", "llp", norm, 0.94)
        elif re.search(r"\b(partnership|पार्टनरशिप)\b", low) or (
            re.search(r"(?<!delivery\s)(?<!swiggy\s)(?<!zomato\s)(?<!channel\s)(?<!business\s)\bpartner\b", low)
            and not _is_negated_near(low, low.find("partner"))
        ):
            add("entity_type", "partnership", norm, 0.91)

    # 4. Operating states count
    if "operating_states_count" in allowed_keys:
        state_names = [
            "maharashtra", "karnataka", "gujarat", "delhi", "tamil nadu", "telangana",
            "west bengal", "uttar pradesh", "rajasthan", "kerala", "punjab", "haryana",
            "madhya pradesh", "goa", "bihar",
        ]
        city_to_state = {
            "pune": "maharashtra", "mumbai": "maharashtra", "nagpur": "maharashtra",
            "bengaluru": "karnataka", "bangalore": "karnataka",
            "ahmedabad": "gujarat", "surat": "gujarat",
            "chennai": "tamil nadu", "hyderabad": "telangana",
            "kolkata": "west bengal", "jaipur": "rajasthan", "kochi": "kerala",
            "delhi": "delhi", "noida": "uttar pradesh", "gurgaon": "haryana", "gurugram": "haryana",
        }
        mentioned_states = {s for s in state_names if s in low}
        for city, st in city_to_state.items():
            if re.search(rf"\b{re.escape(city)}\b", low):
                mentioned_states.add(st)

        m_cnt = re.search(r"(\d+)\s*(?:states?|rajya|राज्य|uts?)", low)
        if m_cnt:
            add("operating_states_count", int(m_cnt.group(1)), m_cnt.group(0), 0.94)
        elif any(k in low for k in ["multi-state", "multistate", "multiple states", "do state", "2 states", "interstate branch", "pan india", "pan-india"]):
            add("operating_states_count", 2, norm, 0.89)
        elif len(mentioned_states) >= 2:
            add("operating_states_count", len(mentioned_states), f"states detected: {sorted(mentioned_states)}", 0.9)
        elif any(k in low for k in ["only one state", "single state", "sirf ek state", "sirf maharashtra", "ek hi state", "one state", "1 state"]) or (
            "only in " in low and len(mentioned_states) == 1
        ):
            add("operating_states_count", 1, norm, 0.92)
        elif len(mentioned_states) == 1 and last_asked_fact == "operating_states_count":
            add("operating_states_count", 1, f"state detected: {list(mentioned_states)[0]}", 0.88)

    # 5. Import / Export
    if "has_import_export" in allowed_keys:
        m_ie = re.search(r"\b(import|export|निर्यात|आयात)\b", low)
        if m_ie:
            neg = _is_negated_near(low, m_ie.start())
            add("has_import_export", not neg, m_ie.group(0) + (" (negated)" if neg else ""), 0.92)
        elif "domestic only" in low or "india only" in low or "sirf india" in low:
            add("has_import_export", False, norm, 0.9)

    # 6. Pan-India E-Commerce Platform
    if "is_ecommerce_platform" in allowed_keys:
        m_ec = re.search(r"\b(e-?commerce platform|pan-?india online|interstate online|own marketplace|amazon|flipkart)\b", low)
        if m_ec:
            neg = _is_negated_near(low, m_ec.start())
            add("is_ecommerce_platform", not neg, m_ec.group(0), 0.87)
        elif last_asked_fact == "is_ecommerce_platform":
            if any(w in low for w in ["no", "nahi", "nope", "false", "नहीं"]):
                add("is_ecommerce_platform", False, norm, 0.9)
            elif any(w in low for w in ["yes", "haan", "ha", "true", "हाँ"]):
                add("is_ecommerce_platform", True, norm, 0.9)

    # 7. Third-party aggregator ambiguity trigger
    if "lists_on_third_party_aggregator" in allowed_keys:
        m_agg = re.search(r"\b(swiggy|zomato|aggregator|delivery app|marketplace app|blinkit|zepto)\b", low)
        if m_agg:
            neg = _is_negated_near(low, m_agg.start())
            add("lists_on_third_party_aggregator", not neg, m_agg.group(0), 0.91)
        elif last_asked_fact == "lists_on_third_party_aggregator":
            if any(w in low for w in ["no", "nahi", "nope", "नहीं"]):
                add("lists_on_third_party_aggregator", False, norm, 0.9)
            elif any(w in low for w in ["yes", "haan", "ha", "हाँ"]):
                add("lists_on_third_party_aggregator", True, norm, 0.9)

    # 8. Uses water as ingredient
    if "uses_water_as_ingredient" in allowed_keys:
        m_w = re.search(r"\b(water as ingredient|use water|uses water|paani ka use|cooking with water)\b", low)
        if m_w:
            neg = _is_negated_near(low, m_w.start())
            add("uses_water_as_ingredient", not neg, m_w.group(0), 0.88)
        elif last_asked_fact == "uses_water_as_ingredient":
            if any(w in low for w in ["no", "nahi", "dry only", "नहीं"]):
                add("uses_water_as_ingredient", False, norm, 0.9)
            elif any(w in low for w in ["yes", "haan", "ha", "हाँ"]):
                add("uses_water_as_ingredient", True, norm, 0.9)

    # 9. Potable water availability
    if "potable_water_available" in allowed_keys:
        if (
            any(k in low for k in ["no potable water", "no drinking water", "paani nahi", "saaf paani nahi", "water unavailable", "non-potable", "borewell unverified", "peene layak paani nahi", "water nahi"])
            or re.search(r"(potable water|drinking water|saaf paani|peene layak paani).{0,18}\b(nahi|nahin|no|not|unavailable|missing|नहीं)\b", low)
        ):
            add("potable_water_available", False, norm, 0.94)
        elif any(k in low for k in ["potable water available", "clean drinking water", "saaf paani hai", "municipal water available"]):
            add("potable_water_available", True, norm, 0.91)
        elif last_asked_fact == "potable_water_available":
            if any(w in low for w in ["no", "nahi", "nope", "not yet", "नहीं"]):
                add("potable_water_available", False, norm, 0.92)
            elif any(w in low for w in ["yes", "haan", "ha", "available", "हाँ"]):
                add("potable_water_available", True, norm, 0.92)

    # 10. Valid premises proof
    if "has_valid_premises_proof" in allowed_keys:
        if any(k in low for k in ["no rent agreement", "no premises proof", "no noc", "expired lease", "owner refused noc", "proof nahi", "noc nahi"]):
            add("has_valid_premises_proof", False, norm, 0.93)
        elif any(k in low for k in ["have rent agreement", "have lease", "have sale deed", "registered rent", "noc hai", "proof hai"]):
            add("has_valid_premises_proof", True, norm, 0.91)
        elif last_asked_fact == "has_valid_premises_proof":
            if any(w in low for w in ["no", "nahi", "missing", "expired", "नहीं"]):
                add("has_valid_premises_proof", False, norm, 0.91)
            elif any(w in low for w in ["yes", "haan", "ha", "hai", "हाँ"]):
                add("has_valid_premises_proof", True, norm, 0.91)

    # 11. Daily production capacity
    if "daily_production_kg" in allowed_keys:
        m_cap = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|kilos?|litre|liter|ltr|l)\s*(?:/|\s*per\s*|\s*roz|\s*daily)?", low)
        if m_cap:
            add("daily_production_kg", float(m_cap.group(1)), m_cap.group(0), 0.91)
        elif last_asked_fact == "daily_production_kg":
            num = parse_small_integer(low)
            if num is not None:
                add("daily_production_kg", float(num), norm, 0.85)

    # 12. Business name (simple cue) — redact PII on the full match before truncating
    if "business_name" in allowed_keys:
        m_bn = re.search(r"(?:business name is|company name is|naam hai|called|named)\s+([A-Za-z0-9&.,' -]{3,120})", norm, re.IGNORECASE)
        if m_bn:
            from backend.guardrails.boundary import redact_pii
            clean_name = redact_pii(m_bn.group(1)).strip(" .,")[:45]
            add("business_name", clean_name, redact_pii(m_bn.group(0)), 0.86)

    # Deduplicate keeping last/highest-confidence entry per fact_key
    dedup: dict[str, dict[str, Any]] = {}
    for c in candidates:
        dedup[c["fact_key"]] = c
    return list(dedup.values())


def active_llm_provider() -> str:
    pref = os.getenv("LLM_PROVIDER", "auto").lower()
    if pref in {"gemini", "auto"} and os.getenv("GEMINI_API_KEY"):
        return "gemini_2_5_flash"
    if pref in {"openai", "auto"} and os.getenv("OPENAI_API_KEY"):
        return "openai_gpt_mini"
    return "local_deterministic_lexicon"


def generate_grounded_reply(
    pack: LoadedPack,
    snapshot: EvaluationSnapshot,
    language: str,
    extracted: list[dict[str, Any]],
    diff_summary: str = "",
    guardrail_note: str = "",
) -> dict[str, Any]:
    """
    Construct a concise, jargon-free explanation strictly grounded in deterministic rule outputs
    and verified pack source clauses via Citation Verifier Gate.
    """
    claims: list[dict[str, Any]] = []
    fmap = pack.fact_map()
    is_hi_en = language == "hi-en"
    is_hi = language == "hi"

    def say(en: str, hi_en: str, hi: str) -> str:
        if is_hi:
            return hi
        if is_hi_en:
            return hi_en
        return en

    if guardrail_note:
        claims.append(
            {
                "text": guardrail_note,
                "source_ids": pack.authority_policy.source_ids[:1],
            }
        )

    if diff_summary:
        claims.append(
            {
                "text": diff_summary,
                "source_ids": snapshot.pathway_source_ids or pack.authority_policy.source_ids[:1],
            }
        )

    if snapshot.conflicts:
        c = snapshot.conflicts[0]
        label = fmap[c["fact_key"]].label if c["fact_key"] in fmap else c["fact_key"]
        claims.append(
            {
                "text": say(
                    f"Conflict detected on {label}. Spoken/prior value and document evidence disagree — please resolve which value is accurate before finalizing the pathway.",
                    f"{label} mein mismatch mila hai (pehle batayi value aur document alag hain). Pathway final karne se pehle sahi value confirm karein.",
                    f"{label} में विरोधाभास मिला है। कृपया सही जानकारी की पुष्टि करें।",
                ),
                "source_ids": pack.authority_policy.source_ids[:1],
            }
        )

    for unmet in snapshot.unmet_prerequisites:
        claims.append(
            {
                "text": say(
                    f"Unmet prerequisite: {unmet.title}. {unmet.escalation_message}",
                    f"Zaroori shart poori nahi hai: {unmet.title}. {unmet.escalation_message}",
                    f"अनिवार्य शर्त अधूरी है: {unmet.title}। कृपया पहले इसे पूरा करें।",
                ),
                "source_ids": unmet.source_ids,
            }
        )

    for amb in snapshot.ambiguities:
        claims.append(
            {
                "text": say(
                    f"Clarification needed ({amb.severity}): {amb.title}. {amb.explanation}",
                    f"Adhikari se clarification zaroori hai ({amb.severity}): {amb.title}.",
                    f"स्पष्टीकरण आवश्यक ({amb.severity}): {amb.title}।",
                ),
                "source_ids": amb.source_ids,
            }
        )

    if snapshot.pathway_state == "DETERMINED" and snapshot.pathway_title:
        missing_app_docs = [
            c.title for c in snapshot.checklist
            if c.requirement_status == "APPLICABLE" and c.evidence_status in {"MISSING", "UNREADABLE"}
        ]
        if missing_app_docs:
            claims.append(
                {
                    "text": say(
                        f"Preliminary pathway (rule-based, not an official approval): {snapshot.pathway_title}. {len(missing_app_docs)} required document(s) still missing or unreadable.",
                        f"Rule ke hisaab se sambhavit pathway: {snapshot.pathway_title} (yeh official approval nahi hai). Abhi {len(missing_app_docs)} zaroori document missing/unreadable hain.",
                        f"नियमों के अनुसार संभावित मार्ग: {snapshot.pathway_title} (यह आधिकारिक स्वीकृति नहीं है)। अभी {len(missing_app_docs)} आवश्यक दस्तावेज़ बाकी हैं।",
                    ),
                    "source_ids": snapshot.pathway_source_ids,
                }
            )
        else:
            claims.append(
                {
                    "text": say(
                        f"Your readiness draft is complete for {snapshot.pathway_title}. Remember: this is a simulation/draft only, never a live portal filing or approval.",
                        f"{snapshot.pathway_title} ke liye aapka readiness pack tayyar hai! Yaad rakhein: yeh sirf draft/simulation hai, live filing ya official approval nahi.",
                        f"{snapshot.pathway_title} के लिए आपका रेडीनेस ड्राफ्ट तैयार है। यह केवल एक ड्राफ्ट है, आधिकारिक स्वीकृति नहीं।",
                    ),
                    "source_ids": snapshot.pathway_source_ids,
                }
            )

    # Next single crisp question (minimum-data principle!)
    next_question = ""
    if snapshot.next_recommended_fact and snapshot.next_recommended_fact in fmap and not snapshot.conflicts:
        fd = fmap[snapshot.next_recommended_fact]
        q_text = fd.question_hi if (is_hi and fd.question_hi) else (fd.question_hi_en if is_hi_en else fd.question_en)
        next_question = q_text
        if snapshot.pathway_state == "PENDING_REQUIRED_FACTS":
            claims.append(
                {
                    "text": say(
                        f"Before determining the pathway, I need {len(snapshot.missing_pathway_facts)} required fact(s). Next: {fd.question_en}",
                        f"Pathway finalize karne se pehle mujhe {len(snapshot.missing_pathway_facts)} zaroori baat jaanni hai. Agla sawaal: {fd.question_hi_en}",
                        f"सही मार्ग तय करने से पहले {len(snapshot.missing_pathway_facts)} आवश्यक जानकारी चाहिए। अगला प्रश्न: {q_text}",
                    ),
                    "source_ids": pack.authority_policy.source_ids[:1],
                }
            )
        else:
            claims.append(
                {
                    "text": q_text,
                    "source_ids": pack.authority_policy.source_ids[:1],
                }
            )

    verified_claims, blocked_claims = verify_citations(claims, pack)
    reply_text = " ".join(c["text"] for c in verified_claims).strip()
    if not reply_text:
        reply_text = say(
            "Please share your business activity, entity type, annual turnover, operating states, and import/export status.",
            "Kripya apne business ka kaam, structure, annual turnover, states count, aur import/export details batayein.",
            "कृपया अपने बिज़नेस का प्रकार, संरचना, वार्षिक टर्नओवर, राज्य संख्या और आयात/निर्यात की जानकारी बताएं।",
        )

    return {
        "reply_text": reply_text,
        "next_question": next_question,
        "verified_claims": verified_claims,
        "blocked_claims_count": len(blocked_claims),
        "extracted_count": len(extracted),
        "provider": active_llm_provider(),
    }
