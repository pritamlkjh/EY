from __future__ import annotations

from typing import Any

from backend.engine.safe_expr import eval_bool, eval_num
from backend.models.facts import (
    AmbiguityEval,
    CalculationEval,
    ChecklistEval,
    EvaluationSnapshot,
    FactState,
    PathwayChangeDiff,
    RequirementEval,
)
from backend.models.pack import LoadedPack


def build_fact_env(facts: dict[str, FactState]) -> dict[str, Any]:
    """Return usable values for rules; CONFLICTING facts are withheld as None so rules never guess."""
    env: dict[str, Any] = {}
    for key, fstate in facts.items():
        if fstate.status == "CONFLICTING":
            env[key] = None
        else:
            env[key] = fstate.value
    return env


def detect_conflicts(facts: dict[str, FactState]) -> list[dict[str, Any]]:
    conflicts: list[dict[str, Any]] = []
    for key, fstate in facts.items():
        if fstate.status == "CONFLICTING":
            conflicts.append(
                {
                    "fact_key": key,
                    "current_value": fstate.value,
                    "conflicting_values": fstate.conflicting_values,
                }
            )
    return conflicts


def evaluate_pack(
    pack: LoadedPack,
    facts: dict[str, FactState],
    evidence_by_doc_type: dict[str, list[dict[str, Any]]] | None = None,
) -> EvaluationSnapshot:
    evidence_by_doc_type = evidence_by_doc_type or {}
    env = build_fact_env(facts)
    conflicts = detect_conflicts(facts)
    rule_trace: list[dict[str, Any]] = []

    required_pathway_keys = [f.key for f in pack.facts if f.required_for_pathway]
    missing_pathway_facts = [
        k for k in required_pathway_keys if env.get(k) is None
    ]

    # 1. Pathway determination (strictly deterministic; asks missing facts first!)
    pathway_id: str | None = None
    pathway_title: str | None = None
    pathway_form: str | None = None
    pathway_summary: str | None = None
    pathway_source_ids: list[str] = []
    pathway_state: str = "PENDING_REQUIRED_FACTS"

    preliminary_match = None
    for pw in pack.pathways:
        res = eval_bool(pw.condition, env)
        rule_trace.append(
            {
                "stage": "pathway",
                "rule_id": pw.id,
                "condition": pw.condition,
                "result": res,
                "source_ids": pw.source_ids,
            }
        )
        if res is True and preliminary_match is None:
            preliminary_match = pw

    # Check whether any conflict affects the pathway condition expressions themselves
    conflict_keys = {c["fact_key"] for c in conflicts}
    pathway_expr_blob = " ".join(pw.condition for pw in pack.pathways)
    pathway_has_conflict = any(ck in pathway_expr_blob for ck in conflict_keys)

    if pathway_has_conflict:
        pathway_state = "REQUIRES_CLARIFICATION"
        if preliminary_match:
            pathway_id = preliminary_match.id
            pathway_title = preliminary_match.title
            pathway_form = preliminary_match.form_name
            pathway_summary = preliminary_match.summary
            pathway_source_ids = preliminary_match.source_ids
    elif not missing_pathway_facts and preliminary_match is not None:
        pathway_id = preliminary_match.id
        pathway_title = preliminary_match.title
        pathway_form = preliminary_match.form_name
        pathway_summary = preliminary_match.summary
        pathway_source_ids = preliminary_match.source_ids
        pathway_state = "DETERMINED"
    elif conflicts and preliminary_match is not None:
        # Unrelated fact (e.g. entity_type) still has conflict, but pathway threshold itself is clear
        pathway_id = preliminary_match.id
        pathway_title = preliminary_match.title
        pathway_form = preliminary_match.form_name
        pathway_summary = preliminary_match.summary
        pathway_source_ids = preliminary_match.source_ids
        pathway_state = "REQUIRES_CLARIFICATION"
    elif not missing_pathway_facts and preliminary_match is None:
        pathway_state = "REQUIRES_CLARIFICATION"
    else:
        pathway_state = "PENDING_REQUIRED_FACTS"

    # Inject determined pathway into rule env whenever pathway-driving facts are conflict-free & resolved
    eval_env = dict(env)
    eval_env["pathway"] = pathway_id if (pathway_id is not None and not pathway_has_conflict) else None

    # 2. Ambiguity rules
    triggered_ambiguities: list[AmbiguityEval] = []
    for amb in pack.ambiguities:
        res = eval_bool(amb.condition, eval_env)
        rule_trace.append(
            {
                "stage": "ambiguity",
                "rule_id": amb.id,
                "condition": amb.condition,
                "result": res,
                "source_ids": amb.source_ids,
            }
        )
        if res is True:
            triggered_ambiguities.append(
                AmbiguityEval(
                    id=amb.id,
                    title=amb.title,
                    severity=amb.severity,
                    explanation=amb.explanation,
                    source_ids=amb.source_ids,
                )
            )

    # 3. Requirements matrix: APPLICABLE | CONDITIONAL | INAPPLICABLE | UNRESOLVED
    req_evals: list[RequirementEval] = []
    unmet_prerequisites: list[RequirementEval] = []

    for req in pack.requirements:
        is_app = eval_bool(req.applicable_if, eval_env)
        is_inapp = eval_bool(req.inapplicable_if, eval_env)
        is_cond = eval_bool(req.conditional_if, eval_env)
        is_unmet = eval_bool(req.unmet_if, eval_env)

        if is_unmet is True:
            status = "APPLICABLE"
            reason = f"Unmet condition matched: {req.unmet_if}"
        elif is_app is True:
            status = "APPLICABLE"
            reason = f"Applicable condition matched: {req.applicable_if}"
        elif is_inapp is True:
            status = "INAPPLICABLE"
            reason = f"Inapplicable condition matched: {req.inapplicable_if}"
        elif is_cond is True:
            status = "CONDITIONAL"
            reason = f"Conditional trigger matched: {req.conditional_if}"
        else:
            status = "UNRESOLVED"
            reason = "Insufficient or conflicting facts to finalize requirement status."

        ev = RequirementEval(
            id=req.id,
            title=req.title,
            category=req.category,
            status=status,
            unmet=bool(is_unmet is True),
            explanation=req.explanation,
            reason_trace=reason,
            escalation_message=req.escalation_message if is_unmet is True else "",
            source_ids=req.source_ids,
        )
        req_evals.append(ev)
        if ev.unmet:
            unmet_prerequisites.append(ev)
        rule_trace.append(
            {
                "stage": "requirement",
                "rule_id": req.id,
                "status": status,
                "unmet": ev.unmet,
                "source_ids": req.source_ids,
            }
        )

    # Upgrade pathway state if blocked by unmet prerequisite or high-severity ambiguity
    if unmet_prerequisites:
        pathway_state = "BLOCKED_UNMET_PREREQUISITE"
    elif any(a.severity == "HIGH" for a in triggered_ambiguities) and pathway_state == "DETERMINED":
        pathway_state = "REQUIRES_CLARIFICATION"

    # 4. Deterministic calculations
    calc_evals: list[CalculationEval] = []
    for calc in pack.calculations:
        val = eval_num(calc.expression, eval_env)
        calc_evals.append(
            CalculationEval(
                id=calc.id,
                label=calc.label,
                value=val,
                unit=calc.unit,
                source_ids=calc.source_ids,
            )
        )

    # 5. Checklist status mapped against requirement status + uploaded evidence quality
    req_status_map = {r.id: r.status for r in req_evals}
    req_unmet_map = {r.id: r.unmet for r in req_evals}
    checklist_evals: list[ChecklistEval] = []
    for item in pack.checklist:
        r_status = req_status_map.get(item.requirement_id, "UNRESOLVED")
        docs = evidence_by_doc_type.get(item.doc_type, [])
        doc_names = [d["file_name"] for d in docs]
        if r_status == "INAPPLICABLE":
            ev_status = "NOT_REQUIRED"
        elif req_unmet_map.get(item.requirement_id):
            ev_status = "UNMET"
        elif any(d.get("has_conflict") for d in docs):
            ev_status = "CONFLICTING"
        elif any(d.get("quality_status") == "READABLE" for d in docs):
            ev_status = "READY"
        elif docs and all(d.get("quality_status") != "READABLE" for d in docs):
            ev_status = "UNREADABLE"
        else:
            ev_status = "MISSING"

        checklist_evals.append(
            ChecklistEval(
                id=item.id,
                requirement_id=item.requirement_id,
                title=item.title,
                doc_type=item.doc_type,
                requirement_status=r_status,
                evidence_status=ev_status,
                attached_files=doc_names,
                note=item.note,
                source_ids=item.source_ids,
            )
        )

    # 6. Minimum-questions-next planner (don't ask irrelevant facts!)
    all_fact_keys = [f.key for f in pack.facts if not f.required_for_pathway]
    missing_followup_facts: list[str] = []
    for key in all_fact_keys:
        if key == "business_name":
            continue
        if env.get(key) is not None:
            continue
        # Only ask daily_production_kg when basic_registration & manufacturing/cloud_kitchen
        if key == "daily_production_kg" and not (
            pathway_id == "basic_registration"
            and env.get("activity_type") in {"manufacturing", "cloud_kitchen"}
        ):
            continue
        # Only ask water fields when relevant (not pure dry retail)
        if key in {"uses_water_as_ingredient", "potable_water_available"} and env.get("activity_type") == "packaged_retail_trading":
            continue
        missing_followup_facts.append(key)

    next_fact: str | None = None
    if conflicts:
        next_fact = conflicts[0]["fact_key"]
    elif missing_pathway_facts:
        next_fact = missing_pathway_facts[0]
    elif missing_followup_facts:
        next_fact = missing_followup_facts[0]

    # 7. FSM state & readiness score
    unconfirmed_critical = any(
        f.status in {"UNCONFIRMED", "LOW_CONFIDENCE"} and pack.fact_map().get(k) and pack.fact_map()[k].critical
        for k, f in facts.items()
    )
    applicable_docs = [c for c in checklist_evals if c.requirement_status == "APPLICABLE"]
    ready_docs = [c for c in applicable_docs if c.evidence_status == "READY"]

    if not facts:
        fsm_state = "INTAKE"
    elif conflicts:
        fsm_state = "REVIEWING_CONFLICTS"
    elif missing_pathway_facts:
        fsm_state = "GATHERING_FACTS"
    elif unmet_prerequisites or any(a.severity == "HIGH" for a in triggered_ambiguities):
        fsm_state = "ESCALATED"
    elif unconfirmed_critical:
        fsm_state = "CONFIRMING_CRITICAL"
    elif missing_followup_facts or any(c.evidence_status in {"MISSING", "UNREADABLE"} for c in applicable_docs):
        fsm_state = "COLLECTING_EVIDENCE"
    else:
        fsm_state = "READY_FOR_OUTPUT"

    fact_score = (
        (len(required_pathway_keys) - len(missing_pathway_facts))
        / max(1, len(required_pathway_keys))
    ) * 55
    doc_score = (len(ready_docs) / max(1, len(applicable_docs))) * 35 if applicable_docs else 25
    confirm_score = 0 if (conflicts or unconfirmed_critical or unmet_prerequisites) else 10
    readiness_score_pct = int(round(min(100, fact_score + doc_score + confirm_score)))

    return EvaluationSnapshot(
        pathway_id=pathway_id,
        pathway_title=pathway_title,
        pathway_form=pathway_form,
        pathway_summary=pathway_summary,
        pathway_source_ids=pathway_source_ids,
        pathway_state=pathway_state,  # type: ignore[arg-type]
        missing_pathway_facts=missing_pathway_facts,
        missing_followup_facts=missing_followup_facts,
        next_recommended_fact=next_fact,
        requirements=req_evals,
        checklist=checklist_evals,
        ambiguities=triggered_ambiguities,
        calculations=calc_evals,
        conflicts=conflicts,
        unmet_prerequisites=unmet_prerequisites,
        rule_trace=rule_trace,
        fsm_state=fsm_state,
        readiness_score_pct=readiness_score_pct,
    )


def compute_pathway_diff(
    before: EvaluationSnapshot,
    after: EvaluationSnapshot,
    trigger_fact_key: str | None = None,
    trigger_old_value: Any = None,
    trigger_new_value: Any = None,
) -> PathwayChangeDiff:
    before_req_app = {r.title for r in before.requirements if r.status == "APPLICABLE"}
    after_req_app = {r.title for r in after.requirements if r.status == "APPLICABLE"}
    before_docs = {c.title for c in before.checklist if c.requirement_status == "APPLICABLE"}
    after_docs = {c.title for c in after.checklist if c.requirement_status == "APPLICABLE"}

    newly_req_docs = sorted(after_docs - before_docs)
    removed_docs = sorted(before_docs - after_docs)
    newly_app_reqs = sorted(after_req_app - before_req_app)
    inv_reqs = sorted(before_req_app - after_req_app)

    pathway_changed = (
        before.pathway_id is not None
        and after.pathway_id is not None
        and before.pathway_id != after.pathway_id
    )
    meaningful_change = pathway_changed or bool(newly_req_docs or removed_docs)

    summary = ""
    if pathway_changed:
        summary = (
            f"Pathway switched from {before.pathway_title} to {after.pathway_title} "
            f"due to updated '{trigger_fact_key}' ({trigger_old_value} → {trigger_new_value}). "
            f"{len(newly_req_docs)} document(s) added, {len(removed_docs)} removed."
        )
    elif meaningful_change:
        summary = (
            f"Requirements updated after '{trigger_fact_key}' changed "
            f"({trigger_old_value} → {trigger_new_value})."
        )

    return PathwayChangeDiff(
        changed=meaningful_change,
        previous_pathway_id=before.pathway_id,
        previous_pathway_title=before.pathway_title,
        new_pathway_id=after.pathway_id,
        new_pathway_title=after.pathway_title,
        trigger_fact_key=trigger_fact_key,
        trigger_old_value=trigger_old_value,
        trigger_new_value=trigger_new_value,
        newly_required_docs=newly_req_docs,
        removed_docs=removed_docs,
        newly_applicable_requirements=newly_app_reqs,
        invalidated_requirements=inv_reqs,
        summary=summary,
    )
