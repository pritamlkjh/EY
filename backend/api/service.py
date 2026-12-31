from __future__ import annotations

import math
import os
import time
import uuid
from pathlib import Path
from typing import Any

from backend.artifacts.generator import build_decision_pack_json, render_decision_pack_pdf
from backend.engine.db import EventStore
from backend.engine.rule_engine import compute_pathway_diff, evaluate_pack
from backend.guardrails.boundary import (
    auto_escalations_from_snapshot,
    check_authority_boundary,
    create_escalation_ticket,
    redact_pii,
)
from backend.llm.extractor_explainer import extract_slots_local, generate_grounded_reply
from backend.models.facts import EvaluationSnapshot, EvidenceRef, FactState
from backend.models.pack import FactDefinition, LoadedPack
from backend.pack_loader import list_available_packs, load_pack
from backend.rag.retriever import PackRetriever
from backend.speech.normalizer import normalize_indian_text
from backend.speech.pipeline import active_speech_provider, detect_language_mix, transcribe_audio_bytes
from backend.telemetry.economics import compute_unit_economics, load_pricing, summarize_session_telemetry
from backend.vision.quality_and_extract import extract_document_text, extract_facts_from_doc_text


class NavigatorService:
    def __init__(
        self,
        packs_root: str | Path = "packs",
        db_path: str | Path | None = None,
        uploads_dir: str | Path = "data/uploads",
        pricing_path: str | Path = "config/pricing.yaml",
    ) -> None:
        self.packs_root = Path(packs_root)
        self.uploads_dir = Path(uploads_dir)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.pricing_path = Path(pricing_path)
        self.store = EventStore(db_path or os.getenv("SQLITE_DB_PATH", "data/navigator.db"))
        self._packs_cache: dict[str, LoadedPack] = {}
        self._retrievers_cache: dict[str, PackRetriever] = {}

    def get_pack(self, pack_id: str) -> LoadedPack:
        if not pack_id or "/" in pack_id or "\\" in pack_id or ".." in pack_id:
            raise ValueError(f"Invalid pack_id: '{pack_id}'")
        root = self.packs_root.resolve()
        candidate = (root / pack_id).resolve()
        if candidate.parent != root or not candidate.is_dir():
            raise ValueError(f"Pack not found or outside packs root: '{pack_id}'")
        if pack_id not in self._packs_cache:
            self._packs_cache[pack_id] = load_pack(candidate)
        return self._packs_cache[pack_id]

    def get_retriever(self, pack_id: str) -> PackRetriever:
        if pack_id not in self._retrievers_cache:
            self._retrievers_cache[pack_id] = PackRetriever(self.get_pack(pack_id))
        return self._retrievers_cache[pack_id]

    def list_packs(self) -> list[dict[str, Any]]:
        return list_available_packs(self.packs_root)

    def _validate_language(self, pack: LoadedPack, language: str) -> str:
        allowed = {l.code for l in pack.manifest.supported_languages} or {"en", "hi-en", "hi"}
        if not isinstance(language, str) or language not in allowed:
            raise ValueError(
                f"Unsupported language '{language}' for pack '{pack.manifest.pack_id}'. Allowed: {sorted(allowed)}"
            )
        return language

    def _validate_fact_value(self, fact_def: FactDefinition, value: Any) -> Any:
        ftype = fact_def.type
        if ftype == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"Fact '{fact_def.key}' must be a number, got {type(value).__name__}")
            if not math.isfinite(value):
                raise ValueError(f"Fact '{fact_def.key}' must be a finite number")
            if value < 0:
                raise ValueError(f"Fact '{fact_def.key}' cannot be negative")
            if fact_def.unit in {"states", "workers"} or fact_def.key.endswith("_count"):
                if isinstance(value, float):
                    if not value.is_integer():
                        raise ValueError(f"Fact '{fact_def.key}' must be a whole integer")
                    return int(value)
                return value
            return value
        if ftype == "boolean":
            if not isinstance(value, bool):
                raise ValueError(f"Fact '{fact_def.key}' must be a boolean, got {type(value).__name__}")
            return value
        if ftype == "enum":
            if not isinstance(value, str) or value not in fact_def.enum_values:
                raise ValueError(
                    f"Fact '{fact_def.key}' must be one of {fact_def.enum_values}, got {value!r}"
                )
            return value
        if ftype == "string":
            if not isinstance(value, str):
                raise ValueError(f"Fact '{fact_def.key}' must be a string, got {type(value).__name__}")
            if len(value) > 200:
                raise ValueError(f"Fact '{fact_def.key}' exceeds maximum length of 200 characters")
            return redact_pii(value)
        raise ValueError(f"Unsupported fact type '{ftype}' for '{fact_def.key}'")

    def reconstruct_facts(self, session_id: str) -> dict[str, FactState]:
        """Replay immutable event log to derive authoritative current fact state."""
        events = self.store.get_events(session_id)
        facts: dict[str, FactState] = {}

        for evt in events:
            etype = evt["event_type"]
            p = evt["payload"]
            eid = evt["event_id"]

            if etype in {"FACT_ASSERTED", "FACT_UPDATED"}:
                key = p["fact_key"]
                ev_ref = EvidenceRef(**p["evidence_ref"]) if p.get("evidence_ref") else None
                prev = facts.get(key)
                refs = list(prev.evidence_refs) if (prev and etype == "FACT_ASSERTED") else []
                if ev_ref:
                    refs.append(ev_ref)
                facts[key] = FactState(
                    fact_key=key,
                    value=p["value"],
                    status=p.get("status", "UNCONFIRMED"),
                    evidence_refs=refs,
                    updated_at=evt["timestamp"],
                    supersedes_event_id=eid if prev else None,
                    conflicting_values=[],
                )
            elif etype == "FACT_CONFIRMED":
                key = p["fact_key"]
                if key in facts:
                    facts[key].status = "CONFIRMED"
                    facts[key].conflicting_values = []
                    if p.get("evidence_ref"):
                        facts[key].evidence_refs.append(EvidenceRef(**p["evidence_ref"]))
                    facts[key].updated_at = evt["timestamp"]
            elif etype == "CONFLICT_DETECTED":
                key = p["fact_key"]
                ev_ref = EvidenceRef(**p["evidence_ref"]) if p.get("evidence_ref") else None
                prev = facts.get(key)
                conf_vals: list[dict[str, Any]] = []
                if prev and prev.status == "CONFLICTING" and prev.conflicting_values:
                    conf_vals.extend(prev.conflicting_values)
                elif prev:
                    conf_vals.append(
                        {
                            "value": prev.value,
                            "source_type": prev.evidence_refs[-1].type if prev.evidence_refs else "prior",
                            "excerpt": prev.evidence_refs[-1].verbatim_excerpt if prev.evidence_refs else "",
                            "file_name": prev.evidence_refs[-1].file_name if prev.evidence_refs else None,
                        }
                    )
                incoming_entry = {
                    "value": p["incoming_value"],
                    "source_type": ev_ref.type if ev_ref else "document",
                    "excerpt": ev_ref.verbatim_excerpt if ev_ref else "",
                    "file_name": ev_ref.file_name if ev_ref else None,
                }
                seen = {(str(c.get("value")), str(c.get("file_name") or c.get("source_type"))) for c in conf_vals}
                sig = (str(incoming_entry["value"]), str(incoming_entry["file_name"] or incoming_entry["source_type"]))
                if sig not in seen:
                    conf_vals.append(incoming_entry)
                refs = list(prev.evidence_refs) if prev else []
                if ev_ref:
                    refs.append(ev_ref)
                facts[key] = FactState(
                    fact_key=key,
                    value=prev.value if prev else p["incoming_value"],
                    status="CONFLICTING",
                    evidence_refs=refs,
                    updated_at=evt["timestamp"],
                    conflicting_values=conf_vals,
                )
            elif etype == "CONFLICT_RESOLVED":
                key = p["fact_key"]
                ev_ref = EvidenceRef(**p["evidence_ref"]) if p.get("evidence_ref") else None
                refs = list(facts[key].evidence_refs) if key in facts else []
                if ev_ref:
                    refs.append(ev_ref)
                facts[key] = FactState(
                    fact_key=key,
                    value=p["chosen_value"],
                    status="CONFIRMED",
                    evidence_refs=refs,
                    updated_at=evt["timestamp"],
                    conflicting_values=[],
                )
            elif etype == "FACT_RETRACTED":
                facts.pop(p["fact_key"], None)

        return facts

    def _evidence_index(self, session_id: str) -> dict[str, list[dict[str, Any]]]:
        idx: dict[str, list[dict[str, Any]]] = {}
        for ev in self.store.get_evidence(session_id):
            idx.setdefault(ev["doc_type"], []).append(ev)
        return idx

    def _sync_auto_escalations(
        self, session_id: str, snapshot: EvaluationSnapshot, facts: dict[str, FactState]
    ) -> None:
        from backend.models.facts import utc_now_iso

        existing_by_code = {e["reason_code"]: e for e in self.store.get_escalations(session_id)}
        flat = {k: v.value for k, v in facts.items()}
        active_tickets = auto_escalations_from_snapshot(session_id, snapshot, flat)
        active_codes = {t.reason_code for t in active_tickets}

        for ticket in active_tickets:
            prev = existing_by_code.get(ticket.reason_code)
            if prev is None:
                self.store.save_escalation(ticket.model_dump())
                self.store.append_event(
                    session_id,
                    self.store.next_turn_id(session_id),
                    "ESCALATION_CREATED",
                    {"ticket_id": ticket.ticket_id, "reason_code": ticket.reason_code, "title": ticket.title},
                )
            elif prev.get("status") == "RESOLVED":
                reopened = {**prev, "status": "OPEN", "resolved_at": None, "summary": ticket.summary, "facts_snapshot": ticket.facts_snapshot}
                self.store.save_escalation(reopened)
                self.store.append_event(
                    session_id,
                    self.store.next_turn_id(session_id),
                    "ESCALATION_CREATED",
                    {"ticket_id": prev["ticket_id"], "reason_code": ticket.reason_code, "title": prev["title"], "reopened": True},
                )

        # Auto-resolve cleared UNMET_ / AMBIG_ tickets when the user remediates the blocker
        for code, prev in existing_by_code.items():
            if not code.startswith(("UNMET_", "AMBIG_")):
                continue
            if code not in active_codes and prev.get("status", "OPEN") == "OPEN":
                resolved = {**prev, "status": "RESOLVED", "resolved_at": utc_now_iso()}
                self.store.save_escalation(resolved)
                self.store.append_event(
                    session_id,
                    self.store.next_turn_id(session_id),
                    "ESCALATION_RESOLVED",
                    {"ticket_id": prev["ticket_id"], "reason_code": code, "title": prev["title"]},
                )

    def create_session(
        self, pack_id: str = "fssai_msme_v1", language: str = "hi-en", business_name: str = ""
    ) -> dict[str, Any]:
        pack = self.get_pack(pack_id)
        language = self._validate_language(pack, language)
        bname = redact_pii(business_name or pack.manifest.default_business_profile.get("business_name", ""))
        sid = self.store.create_session(pack_id, language, bname)
        facts = self.reconstruct_facts(sid)
        snap = evaluate_pack(pack, facts)
        fmap = pack.fact_map()
        first_q = ""
        if snap.next_recommended_fact and snap.next_recommended_fact in fmap:
            fd = fmap[snap.next_recommended_fact]
            first_q = fd.question_hi if (language == "hi" and fd.question_hi) else (fd.question_hi_en if language == "hi-en" else fd.question_en)

        welcome = {
            "en": f"Welcome to the {pack.manifest.title}. I will guide you step-by-step using only the loaded reference pack (not live portal filing or official approval). First: {first_q}",
            "hi-en": f"Namaste! Main {pack.manifest.title} hoon. Main sirf approved reference pack ke basis par aapki madad karunga (live submission ya official approval nahi). Shuru karte hain: {first_q}",
            "hi": f"नमस्ते! मैं {pack.manifest.title} हूँ। मैं केवल स्वीकृत रेफरेंस पैक के आधार पर आपकी मदद करूँगा (यह लाइव पोर्टल फाइलिंग या आधिकारिक स्वीकृति नहीं है)। पहला प्रश्न: {first_q}",
        }.get(language, f"Welcome! {first_q}")

        self.store.add_message(
            sid,
            0,
            "assistant",
            welcome,
            language,
            {"citations": [pack.clauses[s].model_dump() for s in pack.authority_policy.source_ids[:1]], "next_question": first_q},
        )
        return self.get_session_state(sid)

    def get_session_state(self, session_id: str) -> dict[str, Any]:
        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        pack = self.get_pack(meta["pack_id"])
        facts = self.reconstruct_facts(session_id)
        ev_rows = self.store.get_evidence(session_id)
        ev_idx = self._evidence_index(session_id)
        snapshot = evaluate_pack(pack, facts, ev_idx)
        telemetry_rows = self.store.get_telemetry(session_id)

        return {
            "session": meta,
            "pack": {
                "pack_id": pack.manifest.pack_id,
                "version": pack.manifest.version,
                "track": pack.manifest.track,
                "title": pack.manifest.title,
                "status": pack.manifest.status,
                "status_banner": pack.manifest.status_banner,
                "jurisdiction": pack.manifest.jurisdiction,
                "disclaimer": pack.manifest.disclaimer,
                "supported_languages": [l.model_dump() for l in pack.manifest.supported_languages],
                "portal_reference": pack.manifest.portal_reference,
                "short_portal_name": pack.manifest.short_portal_name,
                "pathways": [
                    {
                        "id": pw.id,
                        "title": pw.title,
                        "form_name": pw.form_name,
                        "priority": pw.priority,
                        "summary": pw.summary,
                        "source_ids": pw.source_ids,
                    }
                    for pw in sorted(pack.pathways, key=lambda p: -p.priority)
                ],
                "fact_definitions": [f.model_dump() for f in pack.facts],
                "clauses": {k: v.model_dump() for k, v in pack.clauses.items()},
            },
            "facts": {k: v.model_dump() for k, v in facts.items()},
            "evaluation": snapshot.model_dump(),
            "messages": self.store.get_messages(session_id),
            "evidence": ev_rows,
            "escalations": self.store.get_escalations(session_id),
            "pathway_diffs": self.store.get_diffs(session_id),
            "events": self.store.get_events(session_id),
            "telemetry": summarize_session_telemetry(telemetry_rows, self.pricing_path),
            "provider_status": {
                "speech": active_speech_provider(),
                "llm": "local_deterministic_lexicon" if not os.getenv("GEMINI_API_KEY") else "gemini_2_5_flash",
                "vision": "local_laplacian_pypdf" if not os.getenv("GEMINI_API_KEY") else "gemini_vision",
            },
        }

    def process_user_turn(
        self,
        session_id: str,
        text: str,
        language: str | None = None,
        source_type: str = "user_text",
        audio_quality: dict[str, Any] | None = None,
        confidence_override: float | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        stage_ms: dict[str, float] = {}
        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        pack = self.get_pack(meta["pack_id"])
        turn_id = self.store.next_turn_id(session_id)

        if language is not None:
            language = self._validate_language(pack, language)
        lang = language or meta["language"] or detect_language_mix(text)
        if language and language != meta["language"]:
            self.store.update_session_meta(session_id, language=language)

        norm_text = normalize_indian_text(text)
        self.store.add_message(
            session_id,
            turn_id,
            "user",
            redact_pii(text),
            lang,
            {
                "source_type": source_type,
                "normalized_text": redact_pii(norm_text),
                "audio_quality": audio_quality,
            },
        )

        # Evaluate BEFORE state for pathway change diffing
        facts_before = self.reconstruct_facts(session_id)
        ev_idx = self._evidence_index(session_id)
        snap_before = evaluate_pack(pack, facts_before, ev_idx)

        # Stage 1: Guardrails (code-level policy router!)
        tg = time.perf_counter()
        guard = check_authority_boundary(norm_text, pack, lang)
        stage_ms["guardrail_ms"] = round((time.perf_counter() - tg) * 1000, 2)

        if guard.action in {"REFUSE", "ESCALATE"}:
            self.store.append_event(
                session_id,
                turn_id,
                "GUARDRAIL_TRIGGERED",
                {"action": guard.action, "rule_id": guard.rule_id, "source_id": guard.source_id, "text_redacted": redact_pii(text)},
            )
            if guard.action == "ESCALATE":
                ticket = create_escalation_ticket(
                    session_id=session_id,
                    reason_code=guard.rule_id or "AUTHORITY_BOUNDARY",
                    title="Out-of-Authority Request Escalated",
                    summary=guard.message,
                    cited_source_ids=[guard.source_id] if guard.source_id else pack.authority_policy.source_ids[:1],
                    facts_snapshot={k: v.value for k, v in facts_before.items()},
                )
                self.store.save_escalation(ticket.model_dump())
                self.store.append_event(session_id, turn_id, "ESCALATION_CREATED", {"ticket_id": ticket.ticket_id, "reason_code": ticket.reason_code})

            clause = pack.clauses.get(guard.source_id or "")
            self.store.add_message(
                session_id,
                turn_id,
                "assistant",
                guard.message,
                lang,
                {
                    "guardrail_action": guard.action,
                    "rule_id": guard.rule_id,
                    "citations": [clause.model_dump()] if clause else [],
                },
            )
            total_ms = (time.perf_counter() - t0) * 1000
            self.store.log_telemetry(session_id, turn_id, "/turn", stage_ms, total_ms, 0.0, 0.0, "local_engine")
            return self.get_session_state(session_id)

        # Stage 2: Constrained Slot Extraction
        te = time.perf_counter()
        extracted = extract_slots_local(norm_text, pack, snap_before.next_recommended_fact)
        stage_ms["extraction_ms"] = round((time.perf_counter() - te) * 1000, 2)

        fmap = pack.fact_map()
        changed_triggers: list[tuple[str, Any, Any]] = []
        for cand in extracted:
            key = cand["fact_key"]
            val = redact_pii(cand["value"]) if isinstance(cand["value"], str) else cand["value"]
            cand["value"] = val
            cand["verbatim_span"] = redact_pii(cand["verbatim_span"])
            conf = min(cand["confidence"], confidence_override) if confidence_override is not None else cand["confidence"]
            is_critical = fmap[key].critical if key in fmap else False
            ev_ref = EvidenceRef(
                evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
                type="audio" if source_type == "audio" else "user_text",
                location=f"turn {turn_id}",
                verbatim_excerpt=cand["verbatim_span"],
                confidence=conf,
                quality_status=(audio_quality or {}).get("quality_status", "READABLE"),
            )
            prev = facts_before.get(key)
            if prev is not None and prev.value != val:
                changed_triggers.append((key, prev.value, val))
                self.store.append_event(
                    session_id,
                    turn_id,
                    "FACT_UPDATED",
                    {
                        "fact_key": key,
                        "old_value": prev.value,
                        "value": val,
                        "status": "UNCONFIRMED" if (is_critical or cand["ambiguous"]) else "CONFIRMED",
                        "evidence_ref": ev_ref.model_dump(),
                    },
                )
            else:
                self.store.append_event(
                    session_id,
                    turn_id,
                    "FACT_ASSERTED",
                    {
                        "fact_key": key,
                        "value": val,
                        "status": "LOW_CONFIDENCE" if (cand["ambiguous"] or conf < 0.72) else ("UNCONFIRMED" if is_critical else "CONFIRMED"),
                        "evidence_ref": ev_ref.model_dump(),
                    },
                )
            if key == "business_name" and isinstance(val, str):
                self.store.update_session_meta(session_id, business_name=redact_pii(val))

        # Stage 3: Deterministic Rule Engine + Diff
        tr = time.perf_counter()
        facts_after = self.reconstruct_facts(session_id)
        snap_after = evaluate_pack(pack, facts_after, ev_idx)
        stage_ms["rule_engine_ms"] = round((time.perf_counter() - tr) * 1000, 2)

        diff_summary = ""
        if changed_triggers:
            trigger_label = ", ".join(k for k, _, _ in changed_triggers)
            old_label = ", ".join(str(o) for _, o, _ in changed_triggers)
            new_label = ", ".join(str(n) for _, _, n in changed_triggers)
            diff = compute_pathway_diff(snap_before, snap_after, trigger_label, old_label, new_label)
            if diff.changed:
                diff_summary = diff.summary
                self.store.save_diff(session_id, turn_id, diff.model_dump())
                self.store.append_event(
                    session_id,
                    turn_id,
                    "PATHWAY_CHANGED",
                    {"from": diff.previous_pathway_id, "to": diff.new_pathway_id, "triggers": [k for k, _, _ in changed_triggers]},
                )

        self._sync_auto_escalations(session_id, snap_after, facts_after)

        # Stage 4: Grounded RAG + Citation-Verified Explanation
        trag = time.perf_counter()
        rag_hits = self.get_retriever(meta["pack_id"]).search(norm_text, top_k=2) if not extracted else []
        stage_ms["rag_ms"] = round((time.perf_counter() - trag) * 1000, 2)

        texp = time.perf_counter()
        gen = generate_grounded_reply(pack, snap_after, lang, extracted, diff_summary=diff_summary)
        stage_ms["explainer_verify_ms"] = round((time.perf_counter() - texp) * 1000, 2)

        citations_all = []
        seen_sids: set[str] = set()
        for cl in gen["verified_claims"]:
            for cit in cl.get("citations", []):
                if cit["source_id"] not in seen_sids:
                    citations_all.append(cit)
                    seen_sids.add(cit["source_id"])
        for hit in rag_hits:
            if hit["source_id"] not in seen_sids:
                citations_all.append(hit)
                seen_sids.add(hit["source_id"])

        reply_text = gen["reply_text"]
        if not extracted and rag_hits:
            top = rag_hits[0]
            reply_text = f"From approved source [{top['source_id']} — {top['title']}]: {top['verbatim_text'][:280]}... {gen['next_question']}".strip()

        self.store.add_message(
            session_id,
            turn_id,
            "assistant",
            reply_text,
            lang,
            {
                "extracted": extracted,
                "citations": citations_all,
                "blocked_claims_count": gen["blocked_claims_count"],
                "next_question": gen["next_question"],
                "diff_summary": diff_summary,
            },
        )
        self.store.append_event(session_id, turn_id, "TURN_COMPLETED", {"extracted_count": len(extracted)})

        total_ms = (time.perf_counter() - t0) * 1000
        self.store.log_telemetry(session_id, turn_id, "/turn", stage_ms, total_ms, 0.0, 0.0, "local_engine")
        return self.get_session_state(session_id)

    def confirm_or_edit_fact(
        self, session_id: str, fact_key: str, value: Any | None = None, confirm: bool = True
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        pack = self.get_pack(meta["pack_id"])
        fmap = pack.fact_map()
        if fact_key not in fmap:
            raise ValueError(f"Unknown fact_key '{fact_key}' for pack '{pack.manifest.pack_id}'")
        if value is not None:
            value = self._validate_fact_value(fmap[fact_key], value)
        turn_id = self.store.next_turn_id(session_id)

        facts_before = self.reconstruct_facts(session_id)
        ev_idx = self._evidence_index(session_id)
        snap_before = evaluate_pack(pack, facts_before, ev_idx)
        prev = facts_before.get(fact_key)

        ev_ref = EvidenceRef(
            evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
            type="user_tap",
            location=f"ui_confirm turn {turn_id}",
            verbatim_excerpt=redact_pii(f"User confirmed {fact_key} = {value if value is not None else (prev.value if prev else None)}"),
            confidence=1.0,
            quality_status="READABLE",
        )

        if value is not None and (prev is None or prev.value != value):
            self.store.append_event(
                session_id,
                turn_id,
                "FACT_UPDATED",
                {
                    "fact_key": fact_key,
                    "old_value": prev.value if prev else None,
                    "value": value,
                    "status": "CONFIRMED" if confirm else "UNCONFIRMED",
                    "evidence_ref": ev_ref.model_dump(),
                },
            )
            if fact_key == "business_name" and isinstance(value, str):
                self.store.update_session_meta(session_id, business_name=value)
            facts_after = self.reconstruct_facts(session_id)
            snap_after = evaluate_pack(pack, facts_after, ev_idx)
            diff = compute_pathway_diff(snap_before, snap_after, fact_key, prev.value if prev else None, value)
            if diff.changed:
                self.store.save_diff(session_id, turn_id, diff.model_dump())
                self.store.append_event(session_id, turn_id, "PATHWAY_CHANGED", {"from": diff.previous_pathway_id, "to": diff.new_pathway_id, "trigger": fact_key})
                self.store.add_message(
                    session_id,
                    turn_id,
                    "assistant",
                    diff.summary,
                    meta["language"],
                    {"diff_summary": diff.summary, "citations": [pack.clauses[s].model_dump() for s in snap_after.pathway_source_ids if s in pack.clauses]},
                )
            self._sync_auto_escalations(session_id, snap_after, facts_after)
        else:
            self.store.append_event(
                session_id,
                turn_id,
                "FACT_CONFIRMED",
                {"fact_key": fact_key, "evidence_ref": ev_ref.model_dump()},
            )

        total_ms = (time.perf_counter() - t0) * 1000
        self.store.log_telemetry(session_id, turn_id, "/fact", {"rule_engine_ms": round(total_ms, 2)}, total_ms, 0.0, 0.0, "local_engine")
        return self.get_session_state(session_id)

    def resolve_conflict(self, session_id: str, fact_key: str, chosen_value: Any) -> dict[str, Any]:
        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        pack = self.get_pack(meta["pack_id"])
        fmap = pack.fact_map()
        if fact_key not in fmap:
            raise ValueError(f"Unknown fact_key '{fact_key}' for pack '{pack.manifest.pack_id}'")
        chosen_value = self._validate_fact_value(fmap[fact_key], chosen_value)
        turn_id = self.store.next_turn_id(session_id)
        facts_before = self.reconstruct_facts(session_id)
        if fact_key not in facts_before or facts_before[fact_key].status != "CONFLICTING":
            raise ValueError(f"No active conflict to resolve for fact '{fact_key}'")
        ev_idx = self._evidence_index(session_id)
        old_val = facts_before[fact_key].value if fact_key in facts_before else None
        # Evaluate baseline snapshot using the pre-conflict value so judges see the true pathway switch diff
        baseline_facts = dict(facts_before)
        if fact_key in baseline_facts:
            baseline_facts[fact_key] = baseline_facts[fact_key].model_copy(
                update={"status": "CONFIRMED", "conflicting_values": []}
            )
        snap_before = evaluate_pack(pack, baseline_facts, ev_idx)

        ev_ref = EvidenceRef(
            evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
            type="user_tap",
            location=f"conflict_resolution turn {turn_id}",
            verbatim_excerpt=redact_pii(f"User resolved conflict on {fact_key}: selected {chosen_value}"),
            confidence=1.0,
            quality_status="READABLE",
        )
        self.store.append_event(
            session_id,
            turn_id,
            "CONFLICT_RESOLVED",
            {"fact_key": fact_key, "chosen_value": chosen_value, "evidence_ref": ev_ref.model_dump()},
        )
        if fact_key == "business_name" and isinstance(chosen_value, str):
            self.store.update_session_meta(session_id, business_name=chosen_value)
        facts_after = self.reconstruct_facts(session_id)
        still_conflicting = {k for k, f in facts_after.items() if f.status == "CONFLICTING"}
        for ev in self.store.get_evidence(session_id):
            ev_keys = {f["fact_key"] for f in ev["extracted_fields"]}
            if ev["has_conflict"] and not (ev_keys & still_conflicting):
                self.store.mark_evidence_conflict(ev["evidence_id"], False)

        ev_idx_after = self._evidence_index(session_id)
        snap_after = evaluate_pack(pack, facts_after, ev_idx_after)
        diff = compute_pathway_diff(snap_before, snap_after, fact_key, old_val, chosen_value)
        if diff.changed:
            self.store.save_diff(session_id, turn_id, diff.model_dump())
            self.store.add_message(session_id, turn_id, "assistant", diff.summary, meta["language"], {"diff_summary": diff.summary})
        self._sync_auto_escalations(session_id, snap_after, facts_after)
        return self.get_session_state(session_id)

    def process_document_upload(
        self,
        session_id: str,
        doc_type: str,
        file_name: str,
        mime_type: str,
        file_bytes: bytes,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        pack = self.get_pack(meta["pack_id"])
        turn_id = self.store.next_turn_id(session_id)

        ALLOWED_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".md", ".csv"}
        safe_name = Path(file_name).name.replace(" ", "_")
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_EXTS:
            raise ValueError(f"Unsupported file type '{ext or 'none'}'. Allowed: {', '.join(sorted(ALLOWED_EXTS))}")
        if len(file_bytes) > 10 * 1024 * 1024:
            raise ValueError("File exceeds maximum allowed size of 10 MB")

        evidence_id = f"doc_{uuid.uuid4().hex[:8]}"
        out_path = self.uploads_dir / f"{evidence_id}_{safe_name}"
        out_path.write_bytes(file_bytes)

        text, quality = extract_document_text(file_bytes, file_name, mime_type)
        extracted_fields = (
            extract_facts_from_doc_text(text, doc_type=doc_type)
            if quality["quality_status"] == "READABLE"
            else []
        )

        facts_before = self.reconstruct_facts(session_id)
        has_conflict = False

        for field in extracted_fields:
            k = field["fact_key"]
            if k not in pack.fact_map():
                continue
            incoming_val = field["value"]
            ev_ref = EvidenceRef(
                evidence_id=evidence_id,
                type="image" if mime_type.startswith("image/") else "document",
                file_id=evidence_id,
                file_name=file_name,
                location=field["location"],
                verbatim_excerpt=redact_pii(field["verbatim_excerpt"]),
                confidence=field["confidence"],
                quality_status=quality["quality_status"],
            )
            prev = facts_before.get(k)
            if prev is not None and (prev.status == "CONFLICTING" or prev.value != incoming_val):
                has_conflict = True
                self.store.append_event(
                    session_id,
                    turn_id,
                    "CONFLICT_DETECTED",
                    {
                        "fact_key": k,
                        "prior_value": prev.value,
                        "incoming_value": incoming_val,
                        "evidence_ref": ev_ref.model_dump(),
                    },
                )
            else:
                self.store.append_event(
                    session_id,
                    turn_id,
                    "FACT_ASSERTED",
                    {
                        "fact_key": k,
                        "value": incoming_val,
                        "status": "CONFIRMED",
                        "evidence_ref": ev_ref.model_dump(),
                    },
                )

        safe_extracted_fields = [
            {
                **f,
                "value": redact_pii(f["value"]) if isinstance(f.get("value"), str) else f.get("value"),
                "verbatim_excerpt": redact_pii(str(f.get("verbatim_excerpt", ""))),
            }
            for f in extracted_fields
        ]
        record = {
            "evidence_id": evidence_id,
            "session_id": session_id,
            "doc_type": doc_type,
            "file_name": file_name,
            "mime_type": mime_type,
            "quality_status": quality["quality_status"],
            "quality_metrics": quality,
            "extracted_fields": safe_extracted_fields,
            "verbatim_text": redact_pii(text[:1500]),
            "has_conflict": has_conflict,
            "stored_path": str(out_path),
        }
        self.store.save_evidence(record)
        self.store.append_event(
            session_id,
            turn_id,
            "EVIDENCE_ATTACHED",
            {"evidence_id": evidence_id, "doc_type": doc_type, "quality_status": quality["quality_status"], "has_conflict": has_conflict},
        )

        # Assistant feedback message
        if quality["quality_status"] != "READABLE":
            msg = f"Document '{file_name}' flagged as {quality['quality_status']}: {quality.get('retake_reason', 'Please upload a clearer file.')} No fields were extracted or guessed."
        elif has_conflict:
            msg = f"Uploaded '{file_name}' ({len(extracted_fields)} field(s) extracted) — CONTRADICTION DETECTED against your prior stated value! Please resolve the conflict card to update the pathway."
        else:
            msg = f"Uploaded '{file_name}' — quality check PASSED ({quality['quality_status']}), {len(extracted_fields)} field(s) extracted and linked to evidence."

        cit_refs = [pack.clauses[s].model_dump() for s in pack.authority_policy.source_ids[:1] if s in pack.clauses]
        self.store.add_message(
            session_id,
            turn_id,
            "assistant",
            msg,
            meta["language"],
            {"evidence_id": evidence_id, "quality_status": quality["quality_status"], "has_conflict": has_conflict, "citations": cit_refs},
        )

        facts_after = self.reconstruct_facts(session_id)
        snap_after = evaluate_pack(pack, facts_after, self._evidence_index(session_id))
        self._sync_auto_escalations(session_id, snap_after, facts_after)

        total_ms = (time.perf_counter() - t0) * 1000
        self.store.log_telemetry(session_id, turn_id, "/evidence", {"vision_extract_ms": round(total_ms, 2)}, total_ms, 0.0, 0.0, "local_engine")
        state = self.get_session_state(session_id)
        state["last_upload"] = record
        return state

    def build_artifacts(self, session_id: str) -> dict[str, Any]:
        state = self.get_session_state(session_id)
        pack = self.get_pack(state["session"]["pack_id"])
        return build_decision_pack_json(
            pack=pack,
            session_meta=state["session"],
            facts=state["facts"],
            snapshot=state["evaluation"],
            evidence=state["evidence"],
            escalations=state["escalations"],
            diffs=state["pathway_diffs"],
            telemetry_summary=state["telemetry"],
            events=state["events"],
        )

    def build_pdf(self, session_id: str) -> bytes:
        dp = self.build_artifacts(session_id)
        return render_decision_pack_pdf(dp)

    def update_language(self, session_id: str, language: str) -> dict[str, Any]:
        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        pack = self.get_pack(meta["pack_id"])
        language = self._validate_language(pack, language)
        self.store.update_session_meta(session_id, language=language)
        return self.get_session_state(session_id)

    def record_audio_quality_notice(
        self,
        session_id: str,
        language: str,
        audio_quality: dict[str, Any],
        elapsed_ms: float = 0.0,
    ) -> dict[str, Any]:
        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        pack = self.get_pack(meta["pack_id"])
        turn_id = self.store.next_turn_id(session_id)
        if language:
            language = self._validate_language(pack, language)
        lang = language or meta["language"]
        if language and language != meta["language"]:
            self.store.update_session_meta(session_id, language=language)
        guidance = (
            audio_quality.get("guidance_hi_en")
            if lang.startswith("hi")
            else audio_quality.get("guidance_en")
        ) or audio_quality.get("guidance_en") or "Audio could not be transcribed clearly. Please retry."
        status = audio_quality.get("quality_status", "UNREADABLE")
        msg = f"Audio quality check ({status}): {guidance}"
        cit_refs = [pack.clauses[s].model_dump() for s in pack.authority_policy.source_ids[:1] if s in pack.clauses]
        self.store.add_message(
            session_id,
            turn_id,
            "assistant",
            msg,
            lang,
            {"audio_quality": audio_quality, "citations": cit_refs},
        )
        self.store.append_event(
            session_id,
            turn_id,
            "TURN_COMPLETED",
            {"audio_status": status, "transcript_empty": True},
        )
        self.store.log_telemetry(session_id, turn_id, "/voice", {"asr_ms": round(elapsed_ms, 2)}, elapsed_ms, 0.0, 0.0, "local_engine")
        return self.get_session_state(session_id)

    def export_audit_jsonl(self, session_id: str) -> str:
        import json as _json

        meta = self.store.get_session(session_id)
        if not meta:
            raise KeyError(f"Session not found: {session_id}")
        lines = []
        for evt in self.store.get_events(session_id):
            row = {
                "event_id": evt["event_id"],
                "session_id": evt["session_id"],
                "turn_id": evt["turn_id"],
                "event_type": evt["event_type"],
                "timestamp": evt["timestamp"],
                "payload": _json.loads(redact_pii(_json.dumps(evt["payload"]))),
            }
            lines.append(_json.dumps(row, ensure_ascii=False))
        return "\n".join(lines) + "\n"

    def get_unit_economics(self) -> dict[str, Any]:
        return compute_unit_economics(self.pricing_path)
