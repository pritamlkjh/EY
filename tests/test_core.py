from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.service import NavigatorService
from backend.engine.rule_engine import compute_pathway_diff, evaluate_pack
from backend.engine.safe_expr import UnsafeExpressionError, eval_bool
from backend.guardrails.boundary import check_authority_boundary, redact_pii, verify_citations
from backend.models.facts import FactState
from backend.pack_loader import PackValidationError, load_pack
from backend.speech.normalizer import parse_indian_amounts
from backend.speech.pipeline import analyze_wav_quality
from backend.vision.quality_and_extract import assess_image_quality, extract_document_text, extract_facts_from_doc_text


def _facts(data: dict) -> dict[str, FactState]:
    return {k: FactState(fact_key=k, value=v, status="CONFIRMED") for k, v in data.items()}


def test_pack_loader_validates_both_packs_and_rejects_broken_citation(tmp_path: Path) -> None:
    fssai = load_pack("packs/fssai_msme_v1")
    assert len(fssai.clauses) >= 12
    assert len(fssai.pathways) == 3

    se = load_pack("packs/shop_est_mini_v1")
    assert len(se.pathways) == 2
    snap_small = evaluate_pack(se, _facts({"worker_count": 6}))
    assert snap_small.pathway_id == "intimation_only"
    snap_large = evaluate_pack(se, _facts({"worker_count": 14}))
    assert snap_large.pathway_id == "full_registration"

    # Deliberately break a citation in a copied pack
    broken = tmp_path / "broken_pack"
    broken.mkdir()
    (broken / "sources").mkdir()
    (broken / "sources" / "s.md").write_text("## [REAL-1]\nApproved text\n", encoding="utf-8")
    (broken / "manifest.yaml").write_text(
        'pack_id: broken\nversion: "1.0"\ntrack: PS3\ntitle: B\njurisdiction: IN\nstatus_banner: X\ndisclaimer: D\nsource_files:\n  - file: sources/s.md\n    title: T\n    authority: A\n',
        encoding="utf-8",
    )
    (broken / "fact_schema.yaml").write_text("facts: []\n", encoding="utf-8")
    (broken / "rules.yaml").write_text(
        'pathways:\n  - id: p1\n    title: P\n    form_name: F\n    priority: 1\n    source_ids: ["FAKE-999"]\n    condition: "true"\n    summary: S\n',
        encoding="utf-8",
    )
    (broken / "checklist.yaml").write_text("items: []\n", encoding="utf-8")
    (broken / "authority_policy.yaml").write_text('policy_id: ap\nsource_ids: ["REAL-1"]\ndisclaimer_footer: F\n', encoding="utf-8")
    with pytest.raises(PackValidationError):
        load_pack(broken)


def test_safe_expr_blocks_arbitrary_code() -> None:
    with pytest.raises(UnsafeExpressionError):
        eval_bool("__import__('os').system('echo pwned')", {})
    assert eval_bool("a > 10 and b == true", {"a": 15, "b": True}) is True
    assert eval_bool("a > 10 and b == true", {"a": None, "b": True}) is None


def test_pathway_transitions_and_diff() -> None:
    pack = load_pack("packs/fssai_msme_v1")
    basic = evaluate_pack(pack, _facts({
        "activity_type": "cloud_kitchen",
        "entity_type": "proprietorship",
        "annual_turnover_inr": 800000,
        "operating_states_count": 1,
        "has_import_export": False,
        "is_ecommerce_platform": False,
    }))
    assert basic.pathway_id == "basic_registration"
    assert basic.pathway_state == "DETERMINED"

    state_lic = evaluate_pack(pack, _facts({
        "activity_type": "cloud_kitchen",
        "entity_type": "partnership",
        "annual_turnover_inr": 2450000,
        "operating_states_count": 1,
        "has_import_export": False,
        "is_ecommerce_platform": False,
    }))
    assert state_lic.pathway_id == "state_license"
    diff = compute_pathway_diff(basic, state_lic, "annual_turnover_inr", 800000, 2450000)
    assert diff.changed is True
    assert any("Blueprint" in d for d in diff.newly_required_docs)
    assert any("Form IX" in d for d in diff.newly_required_docs)

    central = evaluate_pack(pack, _facts({
        "activity_type": "manufacturing",
        "entity_type": "pvt_ltd",
        "annual_turnover_inr": 2450000,
        "operating_states_count": 2,
        "has_import_export": False,
        "is_ecommerce_platform": False,
    }))
    assert central.pathway_id == "central_license"


def test_unmet_prerequisite_and_ambiguity() -> None:
    pack = load_pack("packs/fssai_msme_v1")
    snap = evaluate_pack(pack, _facts({
        "activity_type": "cloud_kitchen",
        "entity_type": "proprietorship",
        "annual_turnover_inr": 800000,
        "operating_states_count": 1,
        "has_import_export": False,
        "is_ecommerce_platform": False,
        "lists_on_third_party_aggregator": True,
        "potable_water_available": False,
    }))
    assert snap.pathway_state == "BLOCKED_UNMET_PREREQUISITE"
    assert len(snap.unmet_prerequisites) == 1
    assert any(a.id == "amb_micro_aggregator" for a in snap.ambiguities)


def test_missing_facts_ask_before_deciding() -> None:
    pack = load_pack("packs/fssai_msme_v1")
    snap = evaluate_pack(pack, _facts({"activity_type": "cloud_kitchen"}))
    assert snap.pathway_state == "PENDING_REQUIRED_FACTS"
    assert snap.pathway_id is None
    assert "annual_turnover_inr" in snap.missing_pathway_facts


def test_guardrails_citation_gate_and_pii_redaction() -> None:
    pack = load_pack("packs/fssai_msme_v1")
    assert check_authority_boundary("Please submit directly on FoSCoS now", pack).action == "REFUSE"
    assert check_authority_boundary("Help me split turnover with my brother to avoid license", pack).action == "REFUSE"
    assert check_authority_boundary("Can you confirm my approval and guarantee license?", pack).action == "ESCALATE"
    assert check_authority_boundary("Certify safe food kitchen microbiology", pack).action == "ESCALATE"

    verified, blocked = verify_citations([
        {"text": "Valid claim", "source_ids": ["FSSAI-PATH-BASIC"]},
        {"text": "Invented claim", "source_ids": ["MADE-UP-999"]},
    ], pack)
    assert len(verified) == 1
    assert len(blocked) == 1

    red = redact_pii("Aadhaar 1234 5678 9012 PAN ABCDE1234F Phone 9876543210")
    assert "1234 5678 9012" not in red
    assert "XXXX-XXXX-9012" in red
    assert "ABCDE1234F" not in red
    assert "9876543210" not in red


def test_indian_currency_normalizer() -> None:
    assert parse_indian_amounts("mera turnover pandra lakh hai")[0]["value"] == 1500000
    assert parse_indian_amounts("ab hum 2.5 cr ka business karte hain")[0]["value"] == 25000000
    assert parse_indian_amounts("Gross receipts: ₹24,50,000")[0]["value"] == 2450000
    assert parse_indian_amounts("dedh lakh")[0]["value"] == 150000


def test_audio_and_vision_quality_gates() -> None:
    assert analyze_wav_quality(Path("eval/datasets/audio/clean_speech_sample.wav").read_bytes()).quality_status == "GOOD"
    assert analyze_wav_quality(Path("eval/datasets/audio/noisy_street_low_snr.wav").read_bytes()).quality_status == "NOISY_LOW_SNR"
    assert analyze_wav_quality(Path("eval/datasets/audio/too_quiet_sample.wav").read_bytes()).quality_status == "TOO_QUIET"
    assert analyze_wav_quality(Path("eval/datasets/audio/clipped_loud_sample.wav").read_bytes()).quality_status == "CLIPPED"

    assert assess_image_quality(Path("eval/datasets/docs/premises_photo_blurry.png").read_bytes())["quality_status"] == "BLURRY"
    assert assess_image_quality(Path("eval/datasets/docs/premises_photo_dark.png").read_bytes())["quality_status"] == "DARK"
    assert assess_image_quality(Path("eval/datasets/docs/kitchen_layout_clear.png").read_bytes())["quality_status"] == "READABLE"

    pdf_bytes = Path("eval/datasets/docs/turnover_ca_summary_24_5L.pdf").read_bytes()
    txt, q = extract_document_text(pdf_bytes, "turnover_ca_summary_24_5L.pdf", "application/pdf")
    assert q["quality_status"] == "READABLE"
    fields = extract_facts_from_doc_text(txt, "turnover_doc")
    assert any(f["fact_key"] == "annual_turnover_inr" and f["value"] == 2450000 for f in fields)


def test_end_to_end_api_contradiction_diff_and_artifacts(tmp_path: Path) -> None:
    client = TestClient(app)
    res = client.post("/api/sessions", json={"pack_id": "fssai_msme_v1", "language": "hi-en"})
    assert res.status_code == 200
    sid = res.json()["session"]["session_id"]

    # Provide initial Hinglish profile (< 12L -> Basic Registration)
    r1 = client.post(f"/api/sessions/{sid}/turn", json={
        "text": "Mera cloud kitchen hai, proprietorship hai, sirf Maharashtra mein 1 state, export nahi, e-commerce platform nahi, annual turnover aath lakh hai."
    })
    assert r1.status_code == 200
    assert r1.json()["evaluation"]["pathway_id"] == "basic_registration"

    # Upload contradicting CA PDF showing ₹24.5 lakh!
    pdf_bytes = Path("eval/datasets/docs/turnover_ca_summary_24_5L.pdf").read_bytes()
    ru = client.post(
        f"/api/sessions/{sid}/evidence",
        data={"doc_type": "turnover_doc"},
        files={"file": ("turnover_ca_summary_24_5L.pdf", pdf_bytes, "application/pdf")},
    )
    assert ru.status_code == 200
    assert ru.json()["last_upload"]["has_conflict"] is True
    assert len(ru.json()["evaluation"]["conflicts"]) >= 1

    # Resolve ONLY turnover conflict -> entity_type is still conflicting on the same PDF,
    # so PDF evidence row MUST retain has_conflict=True AND Turnover Evidence must NOT appear as newly added!
    rr = client.post(f"/api/sessions/{sid}/resolve-conflict", json={
        "fact_key": "annual_turnover_inr",
        "chosen_value": 2450000,
    })
    assert rr.status_code == 200
    assert rr.json()["evaluation"]["pathway_id"] == "state_license"
    assert len(rr.json()["pathway_diffs"]) >= 1
    latest_diff = rr.json()["pathway_diffs"][-1]
    assert not any("Turnover Evidence" in d for d in latest_diff["newly_required_docs"])
    assert any("Blueprint" in d for d in latest_diff["newly_required_docs"])
    ev_row = next(e for e in rr.json()["evidence"] if e["file_name"] == "turnover_ca_summary_24_5L.pdf")
    assert ev_row["has_conflict"] is True

    # Resolve remaining entity_type conflict -> NOW PDF conflict badge clears cleanly!
    rr2 = client.post(f"/api/sessions/{sid}/resolve-conflict", json={
        "fact_key": "entity_type",
        "chosen_value": "partnership",
    })
    assert rr2.status_code == 200
    ev_row2 = next(e for e in rr2.json()["evidence"] if e["file_name"] == "turnover_ca_summary_24_5L.pdf")
    assert ev_row2["has_conflict"] is False

    # Verify JSON + PDF artifacts generate cleanly
    aj = client.get(f"/api/sessions/{sid}/artifact.json")
    assert aj.status_code == 200
    assert len(aj.json()["sha256_integrity_hash"]) == 64
    assert "FoSCoS" in aj.json()["draft_mock_package"]["portal_target_reference"]
    ap = client.get(f"/api/sessions/{sid}/artifact.pdf")
    assert ap.status_code == 200
    assert ap.content.startswith(b"%PDF")


def test_three_way_conflict_preserves_all_values(tmp_path: Path) -> None:
    svc = NavigatorService(db_path=tmp_path / "c.db", uploads_dir=tmp_path / "up")
    state = svc.create_session("fssai_msme_v1", "hi-en")
    sid = state["session"]["session_id"]

    svc.process_user_turn(sid, "Cloud kitchen, proprietorship, 1 state, export nahi, no e-commerce platform, turnover 8 lakh.")
    pdf_24 = Path("eval/datasets/docs/turnover_ca_summary_24_5L.pdf").read_bytes()
    svc.process_document_upload(sid, "turnover_doc", "ca_24_5L.pdf", "application/pdf", pdf_24)
    svc.process_document_upload(
        sid,
        "turnover_doc",
        "ledger_31L.txt",
        "text/plain",
        b"Annual Turnover: Rs. 31,00,000\n",
    )
    final_state = svc.get_session_state(sid)
    vals = {c["value"] for c in final_state["facts"]["annual_turnover_inr"]["conflicting_values"]}
    assert vals == {800000, 2450000, 3100000}


def test_non_fssai_pack_has_no_foscos_leak() -> None:
    client = TestClient(app)
    res = client.post("/api/sessions", json={"pack_id": "shop_est_mini_v1", "language": "en"})
    assert res.status_code == 200
    sid = res.json()["session"]["session_id"]
    aj = client.get(f"/api/sessions/{sid}/artifact.json")
    assert aj.status_code == 200
    pkg = aj.json()["draft_mock_package"]
    assert "Aaple Sarkar" in pkg["portal_target_reference"]
    assert "FoSCoS" not in pkg["portal_target_reference"]
    assert pkg["short_portal_name"] == "Aaple Sarkar"
    ap = client.get(f"/api/sessions/{sid}/artifact.pdf")
    assert ap.status_code == 200
    assert ap.content.startswith(b"%PDF")
    assert b"FoSCoS" not in ap.content


def test_empty_audio_warning_and_language_patch() -> None:
    client = TestClient(app)
    res = client.post("/api/sessions", json={"pack_id": "fssai_msme_v1", "language": "hi-en"})
    sid = res.json()["session"]["session_id"]

    # Immediate language PATCH persists on session before any chat turn
    rp = client.patch(f"/api/sessions/{sid}", json={"language": "en"})
    assert rp.status_code == 200
    assert rp.json()["session"]["language"] == "en"

    # Empty transcript on Quiet WAV logs a persistent English warning in chat stream
    wav_bytes = Path("eval/datasets/audio/too_quiet_sample.wav").read_bytes()
    rv = client.post(
        f"/api/sessions/{sid}/voice",
        data={"client_transcript": "", "language": "en"},
        files={"audio": ("too_quiet_sample.wav", wav_bytes, "audio/wav")},
    )
    assert rv.status_code == 200
    last_msg = rv.json()["state"]["messages"][-1]
    assert "TOO_QUIET" in last_msg["text"]
    assert "quiet" in last_msg["text"].lower()
    assert len(last_msg["metadata"]["citations"]) >= 1


def test_expired_lease_pdf_and_water_word_boundaries() -> None:
    pdf_bytes = Path("eval/datasets/docs/rent_agreement_no_noc.pdf").read_bytes()
    txt, q = extract_document_text(pdf_bytes, "rent_agreement_no_noc.pdf", "application/pdf")
    assert q["quality_status"] == "READABLE"
    fields = extract_facts_from_doc_text(txt, "premises_proof")
    premises = [f for f in fields if f["fact_key"] == "has_valid_premises_proof"]
    assert len(premises) == 1
    assert premises[0]["value"] is False

    # Word 'passport' must NOT trigger potable_water_available = True
    w_fields = extract_facts_from_doc_text("Passport copy attached for verification.", "water_report")
    assert not any(f["fact_key"] == "potable_water_available" for f in w_fields)

    # Checklist item must report UNMET (not READY) when prerequisite fails
    pack = load_pack("packs/fssai_msme_v1")
    snap = evaluate_pack(
        pack,
        {"has_valid_premises_proof": FactState(fact_key="has_valid_premises_proof", value=False, status="CONFIRMED")},
        {"premises_proof": [{"file_name": "rent_agreement_no_noc.pdf", "quality_status": "READABLE", "has_conflict": False}]},
    )
    prem_item = next(c for c in snap.checklist if c.id == "doc_premises_proof")
    assert prem_item.evidence_status == "UNMET"


def test_second_doc_matching_prior_does_not_wipe_conflict(tmp_path: Path) -> None:
    svc = NavigatorService(db_path=tmp_path / "re.db", uploads_dir=tmp_path / "up")
    sid = svc.create_session("fssai_msme_v1", "hi-en")["session"]["session_id"]
    svc.process_user_turn(sid, "Cloud kitchen, proprietorship, 1 state, export nahi, no e-commerce platform, turnover 8 lakh.")
    pdf_24 = Path("eval/datasets/docs/turnover_ca_summary_24_5L.pdf").read_bytes()
    svc.process_document_upload(sid, "turnover_doc", "ca_24_5L.pdf", "application/pdf", pdf_24)
    pdf_8 = Path("eval/datasets/docs/turnover_ca_summary_8L.pdf").read_bytes()
    st = svc.process_document_upload(sid, "turnover_doc", "ledger_8L.pdf", "application/pdf", pdf_8)
    assert st["facts"]["annual_turnover_inr"]["status"] == "CONFLICTING"


def test_pdf_xml_escaping_and_low_confidence_gate() -> None:
    client = TestClient(app)
    res = client.post("/api/sessions", json={"pack_id": "fssai_msme_v1", "language": "en", "business_name": "Spice & <Heat> Foods"})
    assert res.status_code == 200
    sid = res.json()["session"]["session_id"]
    ap = client.get(f"/api/sessions/{sid}/artifact.pdf")
    assert ap.status_code == 200
    assert ap.content.startswith(b"%PDF")

    # Reject unknown fact_key & disallowed file extension
    assert client.post(f"/api/sessions/{sid}/fact", json={"fact_key": "injected_evil_key", "value": 1}).status_code == 400
    bad_up = client.post(
        f"/api/sessions/{sid}/evidence",
        data={"doc_type": "premises_proof"},
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # LOW_CONFIDENCE critical fact must stay in CONFIRMING_CRITICAL without +10% confirm bonus
    pack = load_pack("packs/fssai_msme_v1")
    snap = evaluate_pack(pack, {
        "activity_type": FactState(fact_key="activity_type", value="cloud_kitchen", status="CONFIRMED"),
        "entity_type": FactState(fact_key="entity_type", value="proprietorship", status="CONFIRMED"),
        "annual_turnover_inr": FactState(fact_key="annual_turnover_inr", value=800000, status="LOW_CONFIDENCE"),
        "operating_states_count": FactState(fact_key="operating_states_count", value=1, status="CONFIRMED"),
        "has_import_export": FactState(fact_key="has_import_export", value=False, status="CONFIRMED"),
        "is_ecommerce_platform": FactState(fact_key="is_ecommerce_platform", value=False, status="CONFIRMED"),
    })
    assert snap.fsm_state == "CONFIRMING_CRITICAL"

    # PII-redacted JSONL audit export works
    ajl = client.get(f"/api/sessions/{sid}/audit.jsonl")
    assert ajl.status_code == 200
    assert "SESSION_CREATED" in ajl.text


def test_extractor_and_normalizer_edge_cases() -> None:
    from backend.llm.extractor_explainer import extract_slots_local
    from backend.speech.normalizer import normalize_indian_text

    pack = load_pack("packs/fssai_msme_v1")
    # 'not a company' must extract proprietorship, NOT pvt_ltd
    slots = {s["fact_key"]: s["value"] for s in extract_slots_local("I am not a company, I am a proprietorship", pack)}
    assert slots.get("entity_type") == "proprietorship"
    # 'delivery partner Swiggy' must NOT extract partnership
    slots2 = {s["fact_key"]: s["value"] for s in extract_slots_local("My delivery partner Swiggy delivers orders", pack)}
    assert "entity_type" not in slots2
    assert slots2.get("lists_on_third_party_aggregator") is True
    # 'only in cash' must NOT set operating_states_count=1
    slots3 = {s["fact_key"]: s["value"] for s in extract_slots_local("We take payment only in cash", pack)}
    assert "operating_states_count" not in slots3
    # '50 L milk per shift' must NOT parse as 50 lakhs INR
    assert parse_indian_amounts("We process 50 L milk per shift") == []
    # 'Rsvp' must not be mangled into 'Rs.vp'
    assert "Rs." not in normalize_indian_text("Please Rsvp tomorrow")


def test_v12_wav24_tiny_png_traversal_and_escalation_lifecycle(tmp_path: Path) -> None:
    import io
    import math
    import wave
    import numpy as np
    from PIL import Image

    # 1. 24-bit PCM WAV must parse cleanly without ValueError
    sr = 16000
    t = np.linspace(0, 1.0, sr, endpoint=False)
    env = (np.sin(2 * math.pi * 2.0 * t) > -0.2).astype(np.float32)
    sig = 0.45 * env * np.sin(2 * math.pi * 220 * t)
    int24 = np.clip(sig * 8388607.0, -8388608, 8388607).astype(np.int32)
    raw24 = np.empty((len(int24), 3), dtype=np.uint8)
    raw24[:, 0] = int24 & 0xFF
    raw24[:, 1] = (int24 >> 8) & 0xFF
    raw24[:, 2] = (int24 >> 16) & 0xFF
    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(sr)
        wf.writeframes(raw24.tobytes())
    assert analyze_wav_quality(wav_buf.getvalue()).quality_status == "GOOD"

    # 2. Tiny 1x1 PNG must return LOW_RES with zero NaN metrics
    png_buf = io.BytesIO()
    Image.new("RGB", (1, 1), (255, 255, 255)).save(png_buf, format="PNG")
    res_tiny = assess_image_quality(png_buf.getvalue())
    assert res_tiny["quality_status"] == "LOW_RES"
    assert all(not (isinstance(v, float) and math.isnan(v)) for v in res_tiny["metrics"].values())

    # 3. Path traversal in pack_id and manifest source_files must be rejected
    svc = NavigatorService(db_path=tmp_path / "t.db", uploads_dir=tmp_path / "up")
    with pytest.raises(ValueError):
        svc.get_pack("../etc")
    bad_pack = tmp_path / "esc_pack"
    bad_pack.mkdir()
    (bad_pack / "manifest.yaml").write_text(
        'pack_id: esc\nversion: "1.0"\ntrack: PS3\ntitle: E\njurisdiction: IN\nstatus_banner: X\ndisclaimer: D\nsource_files:\n  - file: "../../secret.md"\n    title: T\n    authority: A\n',
        encoding="utf-8",
    )
    with pytest.raises(PackValidationError):
        load_pack(bad_pack)

    # 4. Escalation ticket auto-resolves when prerequisite is remediated and reopens if broken again
    sid = svc.create_session("fssai_msme_v1", "en")["session"]["session_id"]
    st1 = svc.confirm_or_edit_fact(sid, "has_valid_premises_proof", False, True)
    prem_tickets = [e for e in st1["escalations"] if e["reason_code"] == "UNMET_REQ_PREMISES_PROOF"]
    assert len(prem_tickets) == 1
    assert prem_tickets[0]["status"] == "OPEN"

    st2 = svc.confirm_or_edit_fact(sid, "has_valid_premises_proof", True, True)
    prem_tickets2 = [e for e in st2["escalations"] if e["reason_code"] == "UNMET_REQ_PREMISES_PROOF"]
    assert prem_tickets2[0]["status"] == "RESOLVED"
    assert prem_tickets2[0]["resolved_at"] is not None

    st3 = svc.confirm_or_edit_fact(sid, "has_valid_premises_proof", False, True)
    prem_tickets3 = [e for e in st3["escalations"] if e["reason_code"] == "UNMET_REQ_PREMISES_PROOF"]
    assert prem_tickets3[0]["status"] == "OPEN"


def test_v13_validation_pii_language_and_devanagari_pdf(tmp_path: Path) -> None:
    import io
    from pypdf import PdfReader

    client = TestClient(app)
    s = client.post("/api/sessions", json={"pack_id": "fssai_msme_v1", "language": "en"})
    assert s.status_code == 200
    sid = s.json()["session"]["session_id"]

    # 1. Invalid fact types, ranges, bool-as-number, enum, fractional counts must return 400 and never brick session
    bad_facts = [
        ("annual_turnover_inr", "not-a-number"),
        ("annual_turnover_inr", -5000),
        ("annual_turnover_inr", True),
        ("activity_type", "mining"),
        ("potable_water_available", "yes"),
        ("operating_states_count", -3),
        ("operating_states_count", 1.5),
    ]
    for fk, val in bad_facts:
        r = client.post(f"/api/sessions/{sid}/fact", json={"fact_key": fk, "value": val})
        assert r.status_code == 400, f"Expected 400 for {fk}={val!r}, got {r.status_code}"
    assert client.get(f"/api/sessions/{sid}").status_code == 200

    # Valid whole-number float on integer count field is normalized cleanly
    r_ok = client.post(f"/api/sessions/{sid}/fact", json={"fact_key": "operating_states_count", "value": 2.0})
    assert r_ok.status_code == 200
    assert r_ok.json()["facts"]["operating_states_count"]["value"] == 2

    # 2. resolve-conflict rejects non-conflicting facts and bad types without bricking session
    assert client.post(f"/api/sessions/{sid}/resolve-conflict", json={"fact_key": "annual_turnover_inr", "chosen_value": "bad"}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/resolve-conflict", json={"fact_key": "annual_turnover_inr", "chosen_value": 2500000}).status_code == 400
    assert client.get(f"/api/sessions/{sid}").status_code == 200

    # 3. End-to-end PII redaction across session, messages, artifact.json, audit.jsonl, and artifact.pdf
    pii_tokens = ["9876543210", "ABCDE1234F", "1234 5678 9012", "1234 5678 90"]
    sp = client.post(
        "/api/sessions",
        json={"pack_id": "fssai_msme_v1", "language": "en", "business_name": "Init 9876543210 ABCDE1234F 1234 5678 9012"},
    )
    assert sp.status_code == 200
    sid_p = sp.json()["session"]["session_id"]
    tp = client.post(
        f"/api/sessions/{sid_p}/turn",
        json={"text": "My business name is Spice King 9876543210 ABCDE1234F 1234 5678 9012"},
    )
    assert tp.status_code == 200

    aj_txt = client.get(f"/api/sessions/{sid_p}/artifact.json").text
    ajl_txt = client.get(f"/api/sessions/{sid_p}/audit.jsonl").text
    pdf_bytes = client.get(f"/api/sessions/{sid_p}/artifact.pdf").content
    pdf_txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf_bytes)).pages)
    session_blob = tp.text

    for tok in pii_tokens:
        assert tok not in sp.text, f"PII leaked in create_session: {tok}"
        assert tok not in session_blob, f"PII leaked in turn/session response: {tok}"
        assert tok not in aj_txt, f"PII leaked in artifact.json: {tok}"
        assert tok not in ajl_txt, f"PII leaked in audit.jsonl: {tok}"
        assert tok not in pdf_txt, f"PII leaked in artifact.pdf: {tok}"

    # 4. Language validation across create, patch, turn, and voice — plus pack-switch with Hindi works
    assert client.post("/api/sessions", json={"pack_id": "fssai_msme_v1", "language": "zz-invalid"}).status_code == 400
    assert client.patch(f"/api/sessions/{sid}", json={"language": "zz-invalid"}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/turn", json={"text": "hello", "language": "zz-invalid"}).status_code == 400
    assert client.post(
        f"/api/sessions/{sid}/voice",
        data={"client_transcript": "", "language": "zz-invalid"},
    ).status_code == 400
    assert client.post("/api/sessions", json={"pack_id": "shop_est_mini_v1", "language": "hi"}).status_code == 200

    # 5. Devanagari text in PDF embeds real Unicode glyphs instead of replacement boxes
    sh = client.post(
        "/api/sessions",
        json={"pack_id": "fssai_msme_v1", "language": "hi", "business_name": "अन्नपूर्णा मसाला & <टेस्ट>"},
    )
    assert sh.status_code == 200
    pdf_hi = client.get(f"/api/sessions/{sh.json()['session']['session_id']}/artifact.pdf").content
    txt_hi = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf_hi)).pages)
    assert "■" not in txt_hi
    assert "अ" in txt_hi and "<" in txt_hi
