from __future__ import annotations

import hashlib
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.guardrails.boundary import redact_pii
from backend.models.pack import LoadedPack


def _register_unicode_fonts() -> tuple[str, str]:
    """Register a Unicode/Devanagari-capable TTF font family if installed, else fall back to Helvetica."""
    candidates: list[tuple[str, str, str, str]] = []
    env_font = os.getenv("PDF_UNICODE_FONT_PATH", "").strip()
    if env_font:
        candidates.append((env_font, env_font, env_font, env_font))
    candidates.extend([
        (
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansOblique.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBoldOblique.ttf",
        ),
        (
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        ),
    ])
    family_name = "VoiceSetuUnicode"
    for reg_path, bold_path, ital_path, bi_path in candidates:
        if not Path(reg_path).is_file():
            continue
        try:
            pdfmetrics.registerFont(TTFont(f"{family_name}", reg_path))
            b_src = bold_path if Path(bold_path).is_file() else reg_path
            i_src = ital_path if Path(ital_path).is_file() else reg_path
            bi_src = bi_path if Path(bi_path).is_file() else b_src
            pdfmetrics.registerFont(TTFont(f"{family_name}-Bold", b_src))
            pdfmetrics.registerFont(TTFont(f"{family_name}-Italic", i_src))
            pdfmetrics.registerFont(TTFont(f"{family_name}-BoldItalic", bi_src))
            pdfmetrics.registerFontFamily(
                family_name,
                normal=family_name,
                bold=f"{family_name}-Bold",
                italic=f"{family_name}-Italic",
                boldItalic=f"{family_name}-BoldItalic",
            )
            return family_name, f"{family_name}-Bold"
        except Exception:
            continue
    return "Helvetica", "Helvetica-Bold"


_PDF_FONT, _PDF_FONT_BOLD = _register_unicode_fonts()


def _redact_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_pii(obj)
    if isinstance(obj, dict):
        return {k: _redact_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact_obj(item) for item in obj]
    return obj


def build_decision_pack_json(
    pack: LoadedPack,
    session_meta: dict[str, Any],
    facts: dict[str, Any],
    snapshot: dict[str, Any],
    evidence: list[dict[str, Any]],
    escalations: list[dict[str, Any]],
    diffs: list[dict[str, Any]],
    telemetry_summary: dict[str, Any],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build hash-signed, schema-structured Regulatory-Readiness Decision Pack JSON."""
    raw_business_name = (
        facts.get("business_name", {}).get("value")
        or session_meta.get("business_name")
        or pack.manifest.default_business_profile.get("business_name", "Fictional MSME")
    )
    business_name = redact_pii(str(raw_business_name))

    # Draft mock submission (strictly from verified facts, NEVER fabricated!)
    mock_fields: dict[str, Any] = {}
    for fd in pack.facts:
        f_rec = facts.get(fd.key)
        if f_rec and f_rec.get("status") != "CONFLICTING" and f_rec.get("value") is not None:
            mock_fields[fd.key] = {
                "label": fd.label,
                "value": redact_pii(f_rec["value"]) if isinstance(f_rec["value"], str) else f_rec["value"],
                "verification_status": f_rec.get("status", "UNCONFIRMED"),
                "evidence_count": len(f_rec.get("evidence_refs", [])),
            }
        else:
            mock_fields[fd.key] = {
                "label": fd.label,
                "value": "[PENDING VERIFICATION]",
                "verification_status": "CONFLICTING" if (f_rec and f_rec.get("status") == "CONFLICTING") else "MISSING",
                "evidence_count": 0,
            }

    draft_type = (
        "ESCALATION_FOR_OFFICIAL_CLARIFICATION"
        if (escalations or snapshot.get("unmet_prerequisites") or snapshot.get("conflicts"))
        else "DRAFT_MOCK_SUBMISSION"
    )

    payload_core = {
        "schema_version": "1.0.0",
        "artifact_type": "REGULATORY_READINESS_DECISION_PACK",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "session_id": session_meta["session_id"],
        "pack_id": pack.manifest.pack_id,
        "pack_version": pack.manifest.version,
        "pack_status": pack.manifest.status,
        "jurisdiction": pack.manifest.jurisdiction,
        "disclaimer": pack.manifest.disclaimer,
        "submission_warning": "SIMULATED DRAFT ONLY — NOT SUBMITTED TO ANY LIVE GOVERNMENT PORTAL. NOT AN OFFICIAL APPROVAL OR COMPLIANCE CERTIFICATE.",
        "business_profile": {
            "business_name": business_name,
            "language": session_meta.get("language", "hi-en"),
        },
        "determined_pathway": {
            "pathway_id": snapshot.get("pathway_id"),
            "pathway_title": snapshot.get("pathway_title"),
            "form_name": snapshot.get("pathway_form"),
            "pathway_state": snapshot.get("pathway_state"),
            "readiness_score_pct": snapshot.get("readiness_score_pct", 0),
            "source_ids": snapshot.get("pathway_source_ids", []),
            "summary": snapshot.get("pathway_summary"),
        },
        "pathway_change_history": _redact_obj(diffs),
        "facts_and_evidence": {
            k: {
                "value": redact_pii(str(v.get("value"))) if isinstance(v.get("value"), str) else v.get("value"),
                "status": v.get("status"),
                "evidence_refs": _redact_obj(v.get("evidence_refs", [])),
                "conflicting_values": _redact_obj(v.get("conflicting_values", [])),
            }
            for k, v in facts.items()
        },
        "requirements_matrix": snapshot.get("requirements", []),
        "calculations": snapshot.get("calculations", []),
        "document_checklist": snapshot.get("checklist", []),
        "uploaded_evidence_summary": [
            {
                "evidence_id": e["evidence_id"],
                "file_name": e["file_name"],
                "doc_type": e["doc_type"],
                "quality_status": e["quality_status"],
                "has_conflict": e["has_conflict"],
                "extracted_fields": _redact_obj(e["extracted_fields"]),
            }
            for e in evidence
        ],
        "ambiguities": snapshot.get("ambiguities", []),
        "conflicts": _redact_obj(snapshot.get("conflicts", [])),
        "escalations": _redact_obj(escalations),
        "draft_mock_package": {
            "draft_type": draft_type,
            "portal_target_reference": pack.manifest.portal_reference,
            "short_portal_name": pack.manifest.short_portal_name,
            "fields": mock_fields,
            "open_blockers": [
                u["title"] for u in snapshot.get("unmet_prerequisites", [])
            ] + [f"Conflict on {c['fact_key']}" for c in snapshot.get("conflicts", [])],
        },
        "cost_and_latency_summary": telemetry_summary,
        "audit_event_count": len(events),
        "cited_sources_glossary": {
            sid: {
                "title": clause.title,
                "doc_title": clause.doc_title,
                "content_hash": clause.content_hash,
                "excerpt": clause.verbatim_text[:280],
            }
            for sid, clause in pack.clauses.items()
        },
    }

    digest = hashlib.sha256(
        json.dumps(payload_core, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    payload_core["sha256_integrity_hash"] = digest
    return payload_core


def render_decision_pack_pdf(decision_pack: dict[str, Any]) -> bytes:
    """Render a crisp, watermarked, printable multi-page PDF Decision Pack using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Regulatory-Readiness Decision Pack",
    )

    ink = colors.HexColor("#16202A")
    slate = colors.HexColor("#4B5563")
    amber = colors.HexColor("#B45309")
    amber_bg = colors.HexColor("#FEF3C7")
    teal = colors.HexColor("#0F6B5D")
    crimson = colors.HexColor("#B42318")
    light_bg = colors.HexColor("#F7F5F0")
    border = colors.HexColor("#D6D3CB")

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle("t", parent=styles["Heading1"], fontName=_PDF_FONT_BOLD, fontSize=18, textColor=ink, spaceAfter=4)
    s_sub = ParagraphStyle("sub", parent=styles["Normal"], fontName=_PDF_FONT, fontSize=9.5, textColor=slate, spaceAfter=10)
    s_h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName=_PDF_FONT_BOLD, fontSize=12.5, textColor=ink, spaceBefore=12, spaceAfter=6)
    s_body = ParagraphStyle("b", parent=styles["Normal"], fontName=_PDF_FONT, fontSize=9, leading=13, textColor=ink)
    s_small = ParagraphStyle("sm", parent=styles["Normal"], fontName=_PDF_FONT, fontSize=7.8, leading=10.5, textColor=slate)
    s_warn = ParagraphStyle("w", parent=styles["Normal"], fontName=_PDF_FONT, fontSize=8.5, leading=12, textColor=amber)

    story: list[Any] = []

    def _e(val: Any) -> str:
        return xml_escape(str(val if val is not None else ""))

    # Header & Authority Boundary Banner
    story.append(Paragraph("Regulatory-Readiness Decision Pack", s_title))
    story.append(
        Paragraph(
            f"<b>Business:</b> {_e(decision_pack['business_profile']['business_name'])} &nbsp;|&nbsp; "
            f"<b>Session:</b> {_e(decision_pack['session_id'])} &nbsp;|&nbsp; "
            f"<b>Pack:</b> {_e(decision_pack['pack_id'])} v{_e(decision_pack['pack_version'])} ({_e(decision_pack['pack_status'])})",
            s_sub,
        )
    )

    banner = Table([[Paragraph(f"<b>IMPORTANT BOUNDARY:</b> {_e(decision_pack['submission_warning'])}", s_warn)]], colWidths=[178 * mm])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), amber_bg),
        ("BOX", (0, 0), (-1, -1), 0.75, amber),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(banner)
    story.append(Spacer(1, 8))

    # Pathway Summary Box
    pw = decision_pack["determined_pathway"]
    pw_data = [
        [Paragraph("<b>Determined Pathway</b>", s_body), Paragraph(f"<b>{_e(pw.get('pathway_title') or 'Pending Required Facts')}</b>", s_body)],
        [Paragraph("<b>Form / Authority</b>", s_body), Paragraph(_e(pw.get("form_name") or "Pending"), s_body)],
        [Paragraph("<b>Status</b>", s_body), Paragraph(_e(pw.get("pathway_state")), s_body)],
        [Paragraph("<b>Readiness Score</b>", s_body), Paragraph(f"{_e(pw.get('readiness_score_pct', 0))}%", s_body)],
        [Paragraph("<b>Cited Sources</b>", s_body), Paragraph(_e(", ".join(pw.get("source_ids") or []) or "—"), s_body)],
    ]
    pw_tbl = Table(pw_data, colWidths=[50 * mm, 128 * mm])
    pw_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), light_bg),
        ("GRID", (0, 0), (-1, -1), 0.5, border),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(pw_tbl)

    # Pathway Change History (if any)
    diffs = decision_pack.get("pathway_change_history", [])
    if diffs:
        story.append(Paragraph("Pathway Change Impact History", s_h2))
        for d in diffs:
            if d.get("changed"):
                story.append(Paragraph(f"• <b>Turn {_e(d.get('turn_id', '?'))}:</b> {_e(d.get('summary', ''))}", s_body))
                if d.get("newly_required_docs"):
                    story.append(Paragraph(f"&nbsp;&nbsp;+ Added docs: {_e(', '.join(d['newly_required_docs']))}", s_small))
                if d.get("removed_docs"):
                    story.append(Paragraph(f"&nbsp;&nbsp;- Removed docs: {_e(', '.join(d['removed_docs']))}", s_small))

    # Requirements Matrix
    story.append(Paragraph("Requirements Classification Matrix", s_h2))
    req_rows = [[Paragraph("<b>Requirement</b>", s_body), Paragraph("<b>Status</b>", s_body), Paragraph("<b>Sources</b>", s_body)]]
    for r in decision_pack.get("requirements_matrix", []):
        st = r["status"] + (" (UNMET)" if r.get("unmet") else "")
        st_color = crimson if r.get("unmet") else (teal if r["status"] == "APPLICABLE" else slate)
        req_rows.append([
            Paragraph(f"<b>{_e(r['title'])}</b><br/><font size=7 color='#4B5563'>{_e(r['explanation'])}</font>", s_body),
            Paragraph(f"<font color='{st_color.hexval()}'><b>{_e(st)}</b></font>", s_body),
            Paragraph(_e(", ".join(r.get("source_ids", []))), s_small),
        ])
    req_tbl = Table(req_rows, colWidths=[106 * mm, 36 * mm, 36 * mm], repeatRows=1)
    req_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), light_bg),
        ("GRID", (0, 0), (-1, -1), 0.4, border),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(req_tbl)

    # Document Checklist
    story.append(Paragraph("Personalized Document Checklist", s_h2))
    chk_rows = [[Paragraph("<b>Document</b>", s_body), Paragraph("<b>Rule Status</b>", s_body), Paragraph("<b>Evidence</b>", s_body), Paragraph("<b>Files</b>", s_body)]]
    for c in decision_pack.get("document_checklist", []):
        chk_rows.append([
            Paragraph(_e(c["title"]), s_body),
            Paragraph(_e(c["requirement_status"]), s_small),
            Paragraph(f"<b>{_e(c['evidence_status'])}</b>", s_small),
            Paragraph(_e(", ".join(c.get("attached_files", [])) or "—"), s_small),
        ])
    chk_tbl = Table(chk_rows, colWidths=[80 * mm, 30 * mm, 28 * mm, 40 * mm], repeatRows=1)
    chk_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), light_bg),
        ("GRID", (0, 0), (-1, -1), 0.4, border),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(chk_tbl)

    # Escalations / Conflicts
    escs = decision_pack.get("escalations", [])
    confs = decision_pack.get("conflicts", [])
    if escs or confs:
        story.append(Paragraph("Escalations & Unresolved Issues", s_h2))
        for c in confs:
            story.append(Paragraph(f"• <b>Evidence Conflict ({_e(c['fact_key'])}):</b> Multiple conflicting values recorded; manual confirmation required.", s_body))
        for e in escs:
            story.append(Paragraph(f"• <b>[{_e(e['ticket_id'])}] {_e(e['title'])}</b> ({_e(e['severity'])}): {_e(e['summary'])} <i>[Sources: {_e(', '.join(e.get('cited_source_ids', [])))}]</i>", s_body))

    # Draft Mock Submission Package
    mock = decision_pack["draft_mock_package"]
    story.append(Paragraph(f"Draft Mock Submission Summary ({_e(mock['draft_type'])})", s_h2))
    m_rows = [[Paragraph("<b>Field</b>", s_body), Paragraph("<b>Value</b>", s_body), Paragraph("<b>Verification</b>", s_body)]]
    for fobj in mock["fields"].values():
        m_rows.append([
            Paragraph(_e(fobj["label"]), s_small),
            Paragraph(_e(fobj["value"]), s_small),
            Paragraph(_e(fobj["verification_status"]), s_small),
        ])
    m_tbl = Table(m_rows, colWidths=[68 * mm, 76 * mm, 34 * mm], repeatRows=1)
    m_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), light_bg),
        ("GRID", (0, 0), (-1, -1), 0.4, border),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(m_tbl)

    # Telemetry & Audit Integrity Footer
    tel = decision_pack.get("cost_and_latency_summary", {})
    ue = tel.get("unit_economics", {}).get("hybrid_per_journey", {})
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.6, color=border))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"<b>Audit Events:</b> {_e(decision_pack.get('audit_event_count', 0))} &nbsp;|&nbsp; "
            f"<b>Session Latency (p50/p95):</b> {_e(tel.get('p50_ms', 0))}ms / {_e(tel.get('p95_ms', 0))}ms &nbsp;|&nbsp; "
            f"<b>Projected Hybrid Cloud Cost/Journey:</b> Rs. {_e(ue.get('total_inr', 0))} (${_e(ue.get('total_usd', 0))})",
            s_small,
        )
    )
    story.append(
        Paragraph(
            f"<b>SHA-256 Integrity Hash:</b> {_e(decision_pack['sha256_integrity_hash'])}<br/>"
            f"{_e(decision_pack['disclaimer'])}",
            s_small,
        )
    )

    short_portal = decision_pack.get("draft_mock_package", {}).get("short_portal_name", "Live Portal")

    def _add_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont(_PDF_FONT, 7.5)
        canvas.setFillColor(slate)
        canvas.drawString(16 * mm, 9 * mm, f"SIMULATION DRAFT ONLY — NOT SUBMITTED TO {short_portal} — NOT AN OFFICIAL APPROVAL")
        canvas.drawRightString(A4[0] - 16 * mm, 9 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_add_footer, onLaterPages=_add_footer)
    return buf.getvalue()
