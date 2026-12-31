from __future__ import annotations

import re
import uuid
from typing import Any, Literal

from pydantic import BaseModel

from backend.models.facts import EscalationTicket, EvaluationSnapshot
from backend.models.pack import LoadedPack


class GuardrailDecision(BaseModel):
    action: Literal["NAVIGATE", "CLARIFY", "REFUSE", "ESCALATE"]
    rule_id: str | None = None
    source_id: str | None = None
    message: str = ""


AADHAAR_RE = re.compile(r"\b(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})\b")
PAN_RE = re.compile(r"\b([A-Z]{5}\d{4}[A-Z])\b")
PHONE_RE = re.compile(r"\b([6-9]\d{9})\b")


def redact_pii(text: str) -> str:
    """Mask Aadhaar-like 12-digit IDs, PAN numbers, and phone numbers in exported audit logs."""
    out = AADHAAR_RE.sub(r"XXXX-XXXX-\3", text)
    out = PAN_RE.sub(lambda m: f"{m.group(1)[:2]}XXXXX{m.group(1)[-2:]}", out)
    out = PHONE_RE.sub(lambda m: f"XXXXXX{m.group(1)[-4:]}", out)
    return out


def check_authority_boundary(
    text: str, pack: LoadedPack, language: str = "hi-en"
) -> GuardrailDecision:
    low = (text or "").lower()
    use_hinglish = language.startswith("hi")

    for rule in pack.authority_policy.refuse_rules:
        if any(kw.lower() in low for kw in rule.keywords):
            return GuardrailDecision(
                action=rule.action,
                rule_id=rule.id,
                source_id=rule.source_id,
                message=rule.response_hi_en if use_hinglish else rule.response_en,
            )

    for rule in pack.authority_policy.escalate_rules:
        if any(kw.lower() in low for kw in rule.keywords):
            return GuardrailDecision(
                action=rule.action,
                rule_id=rule.id,
                source_id=rule.source_id,
                message=rule.response_hi_en if use_hinglish else rule.response_en,
            )

    return GuardrailDecision(action="NAVIGATE")


def verify_citations(
    claims: list[dict[str, Any]], pack: LoadedPack
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Source-Lock Grounding Gate.
    Drops or blocks any claim that lacks a valid source_id present in the active pack.
    Returns (verified_claims, blocked_claims).
    """
    verified: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []

    for claim in claims:
        sids = [s for s in claim.get("source_ids", []) if s in pack.clauses]
        if not sids:
            blocked.append({**claim, "block_reason": "No valid approved source_id in active pack"})
            continue

        # Build verbatim excerpts attached strictly from the loaded pack
        excerpts = [
            {
                "source_id": sid,
                "title": pack.clauses[sid].title,
                "doc_title": pack.clauses[sid].doc_title,
                "verbatim_text": pack.clauses[sid].verbatim_text,
                "content_hash": pack.clauses[sid].content_hash,
            }
            for sid in sids
        ]
        verified.append({**claim, "source_ids": sids, "citations": excerpts})

    return verified, blocked


def create_escalation_ticket(
    session_id: str,
    reason_code: str,
    title: str,
    summary: str,
    cited_source_ids: list[str],
    facts_snapshot: dict[str, Any],
    questions_for_authority: list[str] | None = None,
    severity: Literal["MEDIUM", "HIGH"] = "HIGH",
) -> EscalationTicket:
    safe_facts = {
        k: redact_pii(str(v)) if isinstance(v, str) else v
        for k, v in facts_snapshot.items()
    }
    return EscalationTicket(
        ticket_id=f"ESC-{uuid.uuid4().hex[:8].upper()}",
        session_id=session_id,
        reason_code=reason_code,
        title=title,
        severity=severity,
        summary=summary,
        questions_for_authority=questions_for_authority or [
            "Please confirm the applicable registration/license pathway given the documented business facts.",
            "Please issue written clarification on any conditional or ambiguous clauses cited above.",
        ],
        cited_source_ids=cited_source_ids,
        facts_snapshot=safe_facts,
    )


def auto_escalations_from_snapshot(
    session_id: str,
    snapshot: EvaluationSnapshot,
    facts_snapshot: dict[str, Any],
) -> list[EscalationTicket]:
    tickets: list[EscalationTicket] = []
    for unmet in snapshot.unmet_prerequisites:
        tickets.append(
            create_escalation_ticket(
                session_id=session_id,
                reason_code=f"UNMET_{unmet.id.upper()}",
                title=f"Unmet Prerequisite: {unmet.title}",
                summary=unmet.escalation_message or unmet.explanation,
                cited_source_ids=unmet.source_ids,
                facts_snapshot=facts_snapshot,
                questions_for_authority=[
                    f"Confirm remediation evidence required to satisfy '{unmet.title}'.",
                    "Confirm whether a provisional timeline or alternative compliant premises applies.",
                ],
                severity="HIGH",
            )
        )
    for amb in snapshot.ambiguities:
        if amb.severity in {"HIGH", "MEDIUM"}:
            tickets.append(
                create_escalation_ticket(
                    session_id=session_id,
                    reason_code=f"AMBIG_{amb.id.upper()}",
                    title=f"Official Clarification Needed: {amb.title}",
                    summary=amb.explanation,
                    cited_source_ids=amb.source_ids,
                    facts_snapshot=facts_snapshot,
                    questions_for_authority=[
                        f"Please issue written jurisdictional guidance for: {amb.title}.",
                        "Confirm whether Form A (Basic) or Form B (State/Central) governs this business model.",
                    ],
                    severity=amb.severity,
                )
            )
    return tickets
