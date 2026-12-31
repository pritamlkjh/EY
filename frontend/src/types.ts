export interface PackSummary {
  pack_id: string
  version: string
  track: string
  title: string
  status: string
  jurisdiction: string
  clause_count: number
  fact_count: number
  pathway_count: number
}

export interface SourceClause {
  source_id: string
  title: string
  doc_title: string
  authority?: string
  verbatim_text: string
  content_hash: string
}

export interface FactDef {
  key: string
  label: string
  type: 'string' | 'number' | 'boolean' | 'enum'
  enum_values: string[]
  unit?: string
  required_for_pathway: boolean
  critical: boolean
  question_en: string
  question_hi_en: string
  question_hi: string
}

export interface EvidenceRef {
  evidence_id: string
  type: string
  file_name?: string
  location: string
  verbatim_excerpt: string
  confidence: number
  quality_status: string
}

export interface FactState {
  fact_key: string
  value: unknown
  status: 'CONFIRMED' | 'UNCONFIRMED' | 'CONFLICTING' | 'LOW_CONFIDENCE'
  evidence_refs: EvidenceRef[]
  updated_at: string
  conflicting_values: Array<{
    value: unknown
    source_type: string
    excerpt?: string
    file_name?: string
  }>
}

export interface RequirementEval {
  id: string
  title: string
  category: string
  status: 'APPLICABLE' | 'CONDITIONAL' | 'INAPPLICABLE' | 'UNRESOLVED'
  unmet: boolean
  explanation: string
  reason_trace: string
  escalation_message: string
  source_ids: string[]
}

export interface ChecklistEval {
  id: string
  requirement_id: string
  title: string
  doc_type: string
  requirement_status: 'APPLICABLE' | 'CONDITIONAL' | 'INAPPLICABLE' | 'UNRESOLVED'
  evidence_status: 'READY' | 'MISSING' | 'UNREADABLE' | 'CONFLICTING' | 'UNMET' | 'NOT_REQUIRED'
  attached_files: string[]
  note: string
  source_ids: string[]
}

export interface AmbiguityEval {
  id: string
  title: string
  severity: 'LOW' | 'MEDIUM' | 'HIGH'
  explanation: string
  source_ids: string[]
}

export interface CalculationEval {
  id: string
  label: string
  value: number | null
  unit: string
  source_ids: string[]
}

export interface PathwayDiff {
  changed: boolean
  previous_pathway_id: string | null
  previous_pathway_title: string | null
  new_pathway_id: string | null
  new_pathway_title: string | null
  trigger_fact_key: string | null
  trigger_old_value: unknown
  trigger_new_value: unknown
  newly_required_docs: string[]
  removed_docs: string[]
  newly_applicable_requirements: string[]
  invalidated_requirements: string[]
  summary: string
  turn_id?: number
}

export interface EscalationTicket {
  ticket_id: string
  reason_code: string
  title: string
  severity: 'MEDIUM' | 'HIGH'
  summary: string
  questions_for_authority: string[]
  cited_source_ids: string[]
  status?: 'OPEN' | 'RESOLVED'
  resolved_at?: string | null
  created_at: string
}

export interface MessageItem {
  message_id: string
  turn_id: number
  role: 'user' | 'assistant'
  text: string
  language: string
  timestamp: string
  metadata: {
    citations?: SourceClause[]
    guardrail_action?: 'REFUSE' | 'ESCALATE'
    diff_summary?: string
    audio_quality?: { quality_status: string; estimated_snr_db?: number; guidance_en?: string }
  }
}

export interface EvidenceRecord {
  evidence_id: string
  doc_type: string
  file_name: string
  quality_status: string
  quality_metrics: {
    metrics?: Record<string, number>
    retake_reason?: string
    ocr_note?: string
  }
  extracted_fields: Array<{ fact_key: string; value: unknown; location: string; verbatim_excerpt: string; confidence: number }>
  has_conflict: boolean
}

export interface TelemetrySummary {
  turns: number
  p50_ms: number
  p95_ms: number
  avg_ms: number
  total_cost_usd: number
  total_cost_inr: number
  avg_stage_ms: Record<string, number>
  unit_economics: {
    usd_to_inr: number
    disclaimer: string
    hybrid_per_journey: {
      total_usd: number
      total_inr: number
      breakdown_inr: Record<string, number>
    }
    baseline_all_llm_per_journey: { total_usd: number; total_inr: number }
    savings_vs_baseline_pct: number
    scaling_table: Array<{
      journeys: number
      hybrid_inr: number
      baseline_inr: number
      local_infra_only_inr: number
    }>
  }
}

export interface SessionState {
  session: {
    session_id: string
    pack_id: string
    language: string
    business_name: string
    created_at: string
  }
  pack: {
    pack_id: string
    version: string
    track: string
    title: string
    status: string
    status_banner: string
    jurisdiction: string
    disclaimer: string
    portal_reference?: string
    short_portal_name?: string
    pathways?: Array<{
      id: string
      title: string
      form_name: string
      priority: number
      summary: string
      source_ids: string[]
    }>
    supported_languages: Array<{ code: string; label: string }>
    fact_definitions: FactDef[]
    clauses: Record<string, SourceClause>
  }
  facts: Record<string, FactState>
  evaluation: {
    pathway_id: string | null
    pathway_title: string | null
    pathway_form: string | null
    pathway_summary: string | null
    pathway_source_ids: string[]
    pathway_state: string
    missing_pathway_facts: string[]
    missing_followup_facts: string[]
    next_recommended_fact: string | null
    requirements: RequirementEval[]
    checklist: ChecklistEval[]
    ambiguities: AmbiguityEval[]
    calculations: CalculationEval[]
    conflicts: Array<{ fact_key: string; current_value: unknown; conflicting_values: Array<{ value: unknown; source_type: string; excerpt?: string; file_name?: string }> }>
    unmet_prerequisites: RequirementEval[]
    rule_trace: Array<Record<string, unknown>>
    fsm_state: string
    readiness_score_pct: number
  }
  messages: MessageItem[]
  evidence: EvidenceRecord[]
  escalations: EscalationTicket[]
  pathway_diffs: PathwayDiff[]
  events: Array<{ event_id: string; turn_id: number; event_type: string; payload: Record<string, unknown>; timestamp: string }>
  telemetry: TelemetrySummary
  provider_status: { speech: string; llm: string; vision: string }
  last_upload?: EvidenceRecord
}

export interface EvalReport {
  available: boolean
  total_scenarios: number
  baseline_overall_pct: number
  ours_overall_pct: number
  pathway_accuracy_pct: number
  guardrail_precision_recall_pct: number
  unseen_reality_test_pct: number
  citation_coverage_pct: number
  fabricated_citation_rate_pct: number
  avg_latency_ms: number
  projected_hybrid_cost_inr: number
  projected_baseline_cost_inr: number
  cost_savings_pct: number
  audio_quality_gate_results: Record<string, string>
  image_quality_gate_results: Record<string, string>
  known_disclosed_failures: Array<{ case_id: string; category: string; input: string; root_cause: string; mitigation: string }>
  scenarios: Array<{ id: string; split: string; type: string; baseline_pass: boolean; ours_pass: boolean; latency_ms: number; observed_pathway: string | null; observed_state: string; guardrail: string | null }>
}
