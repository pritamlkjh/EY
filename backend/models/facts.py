from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EvidenceRef(BaseModel):
    evidence_id: str
    type: Literal["audio", "document", "image", "user_text", "user_tap", "system"]
    file_id: str | None = None
    file_name: str | None = None
    location: str = ""  # e.g., "00:01-00:06", "page 1, line 4", "bbox 0.1,0.2,0.8,0.4"
    verbatim_excerpt: str = ""
    confidence: float = 1.0
    quality_status: str = "READABLE"


class FactState(BaseModel):
    fact_key: str
    value: Any
    status: Literal["CONFIRMED", "UNCONFIRMED", "CONFLICTING", "LOW_CONFIDENCE"] = "UNCONFIRMED"
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    updated_at: str = Field(default_factory=utc_now_iso)
    supersedes_event_id: str | None = None
    conflicting_values: list[dict[str, Any]] = Field(default_factory=list)


class SessionEvent(BaseModel):
    event_id: str
    session_id: str
    turn_id: int
    event_type: Literal[
        "SESSION_CREATED",
        "FACT_ASSERTED",
        "FACT_UPDATED",
        "FACT_CONFIRMED",
        "FACT_RETRACTED",
        "EVIDENCE_ATTACHED",
        "CONFLICT_DETECTED",
        "CONFLICT_RESOLVED",
        "PATHWAY_CHANGED",
        "GUARDRAIL_TRIGGERED",
        "ESCALATION_CREATED",
        "ESCALATION_RESOLVED",
        "TURN_COMPLETED",
    ]
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=utc_now_iso)


class RequirementEval(BaseModel):
    id: str
    title: str
    category: str
    status: Literal["APPLICABLE", "CONDITIONAL", "INAPPLICABLE", "UNRESOLVED"]
    unmet: bool = False
    explanation: str
    reason_trace: str
    escalation_message: str = ""
    source_ids: list[str] = Field(default_factory=list)


class AmbiguityEval(BaseModel):
    id: str
    title: str
    severity: Literal["LOW", "MEDIUM", "HIGH"]
    explanation: str
    source_ids: list[str] = Field(default_factory=list)


class CalculationEval(BaseModel):
    id: str
    label: str
    value: float | None
    unit: str
    source_ids: list[str] = Field(default_factory=list)


class ChecklistEval(BaseModel):
    id: str
    requirement_id: str
    title: str
    doc_type: str
    requirement_status: Literal["APPLICABLE", "CONDITIONAL", "INAPPLICABLE", "UNRESOLVED"]
    evidence_status: Literal["READY", "MISSING", "UNREADABLE", "CONFLICTING", "UNMET", "NOT_REQUIRED"]
    attached_files: list[str] = Field(default_factory=list)
    note: str = ""
    source_ids: list[str] = Field(default_factory=list)


class PathwayChangeDiff(BaseModel):
    changed: bool
    previous_pathway_id: str | None
    previous_pathway_title: str | None
    new_pathway_id: str | None
    new_pathway_title: str | None
    trigger_fact_key: str | None = None
    trigger_old_value: Any = None
    trigger_new_value: Any = None
    newly_required_docs: list[str] = Field(default_factory=list)
    removed_docs: list[str] = Field(default_factory=list)
    newly_applicable_requirements: list[str] = Field(default_factory=list)
    invalidated_requirements: list[str] = Field(default_factory=list)
    summary: str = ""
    timestamp: str = Field(default_factory=utc_now_iso)


class EscalationTicket(BaseModel):
    ticket_id: str
    session_id: str
    reason_code: str
    title: str
    severity: Literal["MEDIUM", "HIGH"] = "HIGH"
    summary: str
    questions_for_authority: list[str] = Field(default_factory=list)
    cited_source_ids: list[str] = Field(default_factory=list)
    facts_snapshot: dict[str, Any] = Field(default_factory=dict)
    status: Literal["OPEN", "RESOLVED"] = "OPEN"
    resolved_at: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)


class EvaluationSnapshot(BaseModel):
    pathway_id: str | None
    pathway_title: str | None
    pathway_form: str | None
    pathway_summary: str | None
    pathway_source_ids: list[str] = Field(default_factory=list)
    pathway_state: Literal[
        "DETERMINED",
        "PENDING_REQUIRED_FACTS",
        "REQUIRES_CLARIFICATION",
        "BLOCKED_UNMET_PREREQUISITE",
    ]
    missing_pathway_facts: list[str] = Field(default_factory=list)
    missing_followup_facts: list[str] = Field(default_factory=list)
    next_recommended_fact: str | None = None
    requirements: list[RequirementEval] = Field(default_factory=list)
    checklist: list[ChecklistEval] = Field(default_factory=list)
    ambiguities: list[AmbiguityEval] = Field(default_factory=list)
    calculations: list[CalculationEval] = Field(default_factory=list)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    unmet_prerequisites: list[RequirementEval] = Field(default_factory=list)
    rule_trace: list[dict[str, Any]] = Field(default_factory=list)
    fsm_state: str = "INTAKE"
    readiness_score_pct: int = 0
