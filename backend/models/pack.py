from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class SourceFileRef(BaseModel):
    file: str
    title: str
    authority: str
    effective_note: str = ""


class LanguageOption(BaseModel):
    code: str
    label: str


class SourceClause(BaseModel):
    source_id: str
    title: str
    doc_title: str
    authority: str
    file: str
    verbatim_text: str
    content_hash: str


class PackManifest(BaseModel):
    pack_id: str
    version: str
    track: Literal["PS1", "PS2", "PS3"]
    title: str
    jurisdiction: str
    status: str = "REFERENCE_SNAPSHOT"
    status_banner: str
    source_files: list[SourceFileRef]
    default_business_profile: dict[str, str] = Field(default_factory=dict)
    supported_languages: list[LanguageOption] = Field(default_factory=list)
    portal_reference: str = "Simulated Draft Portal (Not Connected)"
    short_portal_name: str = "Live Portal"
    disclaimer: str


class FactDefinition(BaseModel):
    key: str
    label: str
    type: Literal["string", "number", "boolean", "enum"]
    enum_values: list[str] = Field(default_factory=list)
    unit: str | None = None
    required_for_pathway: bool = False
    critical: bool = False
    pii_level: Literal["none", "low", "medium", "high"] = "none"
    question_en: str
    question_hi_en: str
    question_hi: str = ""


class PathwayRule(BaseModel):
    id: str
    title: str
    form_name: str
    priority: int
    source_ids: list[str]
    condition: str
    summary: str


class RequirementRule(BaseModel):
    id: str
    title: str
    category: str
    source_ids: list[str]
    applicable_if: str = "false"
    inapplicable_if: str = "false"
    conditional_if: str = "false"
    unmet_if: str = "false"
    escalation_message: str = ""
    explanation: str


class AmbiguityRule(BaseModel):
    id: str
    title: str
    condition: str
    source_ids: list[str]
    severity: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    explanation: str


class CalculationRule(BaseModel):
    id: str
    label: str
    expression: str
    unit: str
    source_ids: list[str]


class ChecklistItemDef(BaseModel):
    id: str
    requirement_id: str
    title: str
    doc_type: str
    accepts_upload: bool = True
    source_ids: list[str]
    note: str = ""


class PolicyRule(BaseModel):
    id: str
    keywords: list[str]
    action: Literal["REFUSE", "ESCALATE"]
    source_id: str
    response_en: str
    response_hi_en: str


class AuthorityPolicy(BaseModel):
    policy_id: str
    source_ids: list[str]
    refuse_rules: list[PolicyRule] = Field(default_factory=list)
    escalate_rules: list[PolicyRule] = Field(default_factory=list)
    disclaimer_footer: str


class LoadedPack(BaseModel):
    manifest: PackManifest
    clauses: dict[str, SourceClause]
    facts: list[FactDefinition]
    pathways: list[PathwayRule]
    requirements: list[RequirementRule]
    ambiguities: list[AmbiguityRule]
    calculations: list[CalculationRule]
    checklist: list[ChecklistItemDef]
    authority_policy: AuthorityPolicy
    pack_dir: str

    def fact_map(self) -> dict[str, FactDefinition]:
        return {f.key: f for f in self.facts}

    def requirements_map(self) -> dict[str, RequirementRule]:
        return {r.id: r for r in self.requirements}
