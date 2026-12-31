from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import yaml

from backend.models.pack import (
    AmbiguityRule,
    AuthorityPolicy,
    CalculationRule,
    ChecklistItemDef,
    FactDefinition,
    LoadedPack,
    PackManifest,
    PathwayRule,
    RequirementRule,
    SourceClause,
)


class PackValidationError(ValueError):
    """Raised when a pack fails schema or referential integrity validation."""


CLAUSE_HEADER_RE = re.compile(r"^##\s+\[([A-Z0-9._-]+)\]\s*(.+?)\s*$", re.MULTILINE)


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise PackValidationError(f"Missing required pack file: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise PackValidationError(f"Pack YAML file must contain an object: {path}")
    return data


def chunk_markdown_sources(
    path: Path, doc_title: str, authority: str, rel_file: str
) -> dict[str, SourceClause]:
    text = path.read_text(encoding="utf-8")
    matches = list(CLAUSE_HEADER_RE.finditer(text))
    clauses: dict[str, SourceClause] = {}
    if not matches:
        raise PackValidationError(f"No [SOURCE-ID] clause headers found in {path}")
    for idx, match in enumerate(matches):
        source_id = match.group(1).strip()
        title = match.group(2).strip()
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        content_hash = hashlib.sha256(f"{source_id}:{body}".encode("utf-8")).hexdigest()[:16]
        if source_id in clauses:
            raise PackValidationError(f"Duplicate source_id '{source_id}' in {path}")
        clauses[source_id] = SourceClause(
            source_id=source_id,
            title=title,
            doc_title=doc_title,
            authority=authority,
            file=rel_file,
            verbatim_text=body,
            content_hash=content_hash,
        )
    return clauses


def _verify_source_ids(label: str, source_ids: list[str], clauses: dict[str, SourceClause]) -> None:
    if not source_ids:
        raise PackValidationError(f"{label} must cite at least one source_id")
    for sid in source_ids:
        if sid not in clauses:
            raise PackValidationError(
                f"{label} references unknown source_id '{sid}' not present in approved pack sources"
            )


def load_pack(pack_dir: Path | str) -> LoadedPack:
    pdir = Path(pack_dir).resolve()
    manifest = PackManifest(**_load_yaml(pdir / "manifest.yaml"))

    clauses: dict[str, SourceClause] = {}
    for sref in manifest.source_files:
        spath = (pdir / sref.file).resolve()
        if not spath.is_relative_to(pdir):
            raise PackValidationError(f"Source file path escapes pack directory: {sref.file}")
        if not spath.exists():
            raise PackValidationError(f"Missing source file referenced by manifest: {spath}")
        if spath.suffix.lower() in {".md", ".txt"}:
            parsed = chunk_markdown_sources(spath, sref.title, sref.authority, sref.file)
        elif spath.suffix.lower() == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(spath))
            parsed = {}
            for page_idx, page in enumerate(reader.pages, start=1):
                body = (page.extract_text() or "").strip()
                if not body:
                    continue
                sid = f"{manifest.pack_id.upper()}-P{page_idx}"
                parsed[sid] = SourceClause(
                    source_id=sid,
                    title=f"{sref.title} — Page {page_idx}",
                    doc_title=sref.title,
                    authority=sref.authority,
                    file=sref.file,
                    verbatim_text=body,
                    content_hash=hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
                )
        else:
            raise PackValidationError(f"Unsupported source file format: {spath.suffix}")

        overlap = set(clauses).intersection(parsed)
        if overlap:
            raise PackValidationError(f"Duplicate source_ids across files: {sorted(overlap)}")
        clauses.update(parsed)

    facts_data = _load_yaml(pdir / "fact_schema.yaml")
    facts = [FactDefinition(**f) for f in facts_data.get("facts", [])]
    fact_keys = {f.key for f in facts}
    if len(fact_keys) != len(facts):
        raise PackValidationError("Duplicate fact keys in fact_schema.yaml")

    rules_data = _load_yaml(pdir / "rules.yaml")
    pathways = sorted(
        [PathwayRule(**p) for p in rules_data.get("pathways", [])],
        key=lambda p: p.priority,
    )
    requirements = [RequirementRule(**r) for r in rules_data.get("requirements", [])]
    ambiguities = [AmbiguityRule(**a) for a in rules_data.get("ambiguities", [])]
    calculations = [CalculationRule(**c) for c in rules_data.get("calculations", [])]

    checklist_data = _load_yaml(pdir / "checklist.yaml")
    checklist = [ChecklistItemDef(**item) for item in checklist_data.get("items", [])]

    policy = AuthorityPolicy(**_load_yaml(pdir / "authority_policy.yaml"))

    # Referential integrity validation — fails fast if ANY rule lacks valid citations or links
    req_ids = {r.id for r in requirements}
    for pw in pathways:
        _verify_source_ids(f"pathway:{pw.id}", pw.source_ids, clauses)
    for req in requirements:
        _verify_source_ids(f"requirement:{req.id}", req.source_ids, clauses)
    for amb in ambiguities:
        _verify_source_ids(f"ambiguity:{amb.id}", amb.source_ids, clauses)
    for calc in calculations:
        _verify_source_ids(f"calculation:{calc.id}", calc.source_ids, clauses)
    for item in checklist:
        _verify_source_ids(f"checklist:{item.id}", item.source_ids, clauses)
        if item.requirement_id not in req_ids:
            raise PackValidationError(
                f"checklist:{item.id} links to unknown requirement_id '{item.requirement_id}'"
            )
    _verify_source_ids("authority_policy", policy.source_ids, clauses)
    for pr in policy.refuse_rules + policy.escalate_rules:
        _verify_source_ids(f"policy_rule:{pr.id}", [pr.source_id], clauses)

    return LoadedPack(
        manifest=manifest,
        clauses=clauses,
        facts=facts,
        pathways=pathways,
        requirements=requirements,
        ambiguities=ambiguities,
        calculations=calculations,
        checklist=checklist,
        authority_policy=policy,
        pack_dir=str(pdir),
    )


def list_available_packs(packs_root: Path | str) -> list[dict[str, Any]]:
    root = Path(packs_root)
    results: list[dict[str, Any]] = []
    if not root.exists():
        return results
    for child in sorted(root.iterdir()):
        if child.is_dir() and (child / "manifest.yaml").exists():
            pack = load_pack(child)
            results.append(
                {
                    "pack_id": pack.manifest.pack_id,
                    "version": pack.manifest.version,
                    "track": pack.manifest.track,
                    "title": pack.manifest.title,
                    "status": pack.manifest.status,
                    "jurisdiction": pack.manifest.jurisdiction,
                    "clause_count": len(pack.clauses),
                    "fact_count": len(pack.facts),
                    "pathway_count": len(pack.pathways),
                }
            )
    return results
