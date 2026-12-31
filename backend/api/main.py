from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from backend.api.service import NavigatorService
from backend.speech.pipeline import transcribe_audio_bytes

MAX_AUDIO_BYTES = 15 * 1024 * 1024
MAX_DOC_BYTES = 10 * 1024 * 1024

app = FastAPI(
    title="EY Techathon 7.0 — MSME Regulatory Navigator (PS3)",
    version="1.1.0",
    description="Voice-first, pack-driven, deterministic Government Interface Navigator (Simulation Only).",
)

_default_origins = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
_allowed_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", _default_origins).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

service = NavigatorService()


class CreateSessionReq(BaseModel):
    pack_id: str = "fssai_msme_v1"
    language: str = "hi-en"
    business_name: str = ""


class TurnReq(BaseModel):
    text: str
    language: str | None = None
    source_type: str = "user_text"


class FactUpdateReq(BaseModel):
    fact_key: str
    value: Any = None
    confirm: bool = True


class ResolveConflictReq(BaseModel):
    fact_key: str
    chosen_value: Any


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "packs": len(service.list_packs())}


@app.get("/api/packs")
def get_packs() -> list[dict[str, Any]]:
    return service.list_packs()


@app.get("/api/sessions")
def list_sessions() -> list[dict[str, Any]]:
    return service.store.list_sessions()


@app.post("/api/sessions")
def create_session(req: CreateSessionReq) -> dict[str, Any]:
    try:
        return service.create_session(req.pack_id, req.language, req.business_name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str) -> dict[str, Any]:
    try:
        return service.get_session_state(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/sessions/{session_id}/turn")
def post_turn(session_id: str, req: TurnReq) -> dict[str, Any]:
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Message text cannot be empty")
    try:
        return service.process_user_turn(session_id, req.text, req.language, req.source_type)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class SessionPatchReq(BaseModel):
    language: str


@app.patch("/api/sessions/{session_id}")
def patch_session(session_id: str, req: SessionPatchReq) -> dict[str, Any]:
    try:
        return service.update_language(session_id, req.language)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/sessions/{session_id}/voice")
async def post_voice(
    session_id: str,
    audio: UploadFile | None = File(default=None),
    client_transcript: str = Form(default=""),
    language: str = Form(default="hi-en"),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    audio_bytes = await audio.read() if audio else b""
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio exceeds 15 MB limit")
    asr = transcribe_audio_bytes(
        audio_bytes,
        language_hint=language,
        client_transcript=client_transcript,
        file_name=(audio.filename if audio and audio.filename else "audio.wav"),
        mime_type=(audio.content_type if audio and audio.content_type else "audio/wav"),
    )
    asr_ms = round((time.perf_counter() - t0) * 1000, 2)

    if not asr.transcript:
        try:
            state = service.record_audio_quality_notice(
                session_id=session_id,
                language=language,
                audio_quality=asr.audio_quality.model_dump(),
                elapsed_ms=asr_ms,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "asr": asr.model_dump(),
            "asr_ms": asr_ms,
            "state": state,
        }

    try:
        state = service.process_user_turn(
            session_id=session_id,
            text=asr.transcript,
            language=language,
            source_type="audio",
            audio_quality=asr.audio_quality.model_dump(),
            confidence_override=asr.confidence if asr.confidence > 0 else None,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"asr": asr.model_dump(), "asr_ms": asr_ms, "state": state}


@app.post("/api/sessions/{session_id}/fact")
def update_fact(session_id: str, req: FactUpdateReq) -> dict[str, Any]:
    try:
        return service.confirm_or_edit_fact(session_id, req.fact_key, req.value, req.confirm)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/sessions/{session_id}/resolve-conflict")
def resolve_conflict(session_id: str, req: ResolveConflictReq) -> dict[str, Any]:
    try:
        return service.resolve_conflict(session_id, req.fact_key, req.chosen_value)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/sessions/{session_id}/evidence")
async def upload_evidence(
    session_id: str,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    data = await file.read()
    if len(data) > MAX_DOC_BYTES:
        raise HTTPException(status_code=413, detail="Document exceeds 10 MB limit")
    try:
        return service.process_document_upload(
            session_id=session_id,
            doc_type=doc_type,
            file_name=file.filename or "upload.bin",
            mime_type=file.content_type or "application/octet-stream",
            file_bytes=data,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/sessions/{session_id}/sources/search")
def search_sources(session_id: str, q: str) -> list[dict[str, Any]]:
    meta = service.store.get_session(session_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Session not found")
    return service.get_retriever(meta["pack_id"]).search(q, top_k=5)


@app.get("/api/sessions/{session_id}/audit.jsonl")
def get_audit_jsonl(session_id: str) -> Response:
    try:
        jsonl = service.export_audit_jsonl(session_id)
        return Response(
            content=jsonl,
            media_type="application/x-ndjson",
            headers={"Content-Disposition": f'attachment; filename="audit_{session_id}.jsonl"'},
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/sessions/{session_id}/escalations/{ticket_id}")
def get_escalation_ticket(session_id: str, ticket_id: str) -> JSONResponse:
    tickets = service.store.get_escalations(session_id)
    match = next((t for t in tickets if t["ticket_id"] == ticket_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Escalation ticket not found")
    return JSONResponse(
        content=match,
        headers={"Content-Disposition": f'attachment; filename="escalation_{ticket_id}.json"'},
    )


@app.get("/api/sessions/{session_id}/artifact.json")
def get_artifact_json(session_id: str) -> JSONResponse:
    try:
        dp = service.build_artifacts(session_id)
        return JSONResponse(
            content=dp,
            headers={"Content-Disposition": f'attachment; filename="decision_pack_{session_id}.json"'},
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/sessions/{session_id}/artifact.pdf")
def get_artifact_pdf(session_id: str) -> Response:
    try:
        pdf_bytes = service.build_pdf(session_id)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="decision_pack_{session_id}.pdf"'},
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/economics")
def get_economics() -> dict[str, Any]:
    return service.get_unit_economics()


@app.get("/api/eval/latest")
def get_eval_latest() -> dict[str, Any]:
    path = Path("eval/latest_report.json")
    if not path.exists():
        return {"available": False, "message": "Run `python eval/run_eval.py` to generate evaluation results."}
    return {"available": True, **json.loads(path.read_text(encoding="utf-8"))}


@app.get("/api/fixtures")
def list_demo_fixtures() -> list[dict[str, str]]:
    """List generated synthetic demo evidence fixtures for one-click stress testing."""
    docs_dir = Path("eval/datasets/docs")
    if not docs_dir.exists():
        return []
    out = []
    for p in sorted(docs_dir.iterdir()):
        if p.is_file():
            out.append({"file_name": p.name, "size_bytes": str(p.stat().st_size)})
    return out


@app.get("/api/fixtures/{file_name}")
def get_demo_fixture(file_name: str) -> Response:
    docs_dir = Path("eval/datasets/docs").resolve()
    target = (docs_dir / Path(file_name).name).resolve()
    if not target.exists() or target.parent != docs_dir:
        raise HTTPException(status_code=404, detail="Fixture not found")
    mime = "application/pdf" if target.suffix.lower() == ".pdf" else "image/png"
    return Response(content=target.read_bytes(), media_type=mime)


@app.get("/api/audio-fixtures/{file_name}")
def get_audio_fixture(file_name: str) -> Response:
    audio_dir = Path("eval/datasets/audio").resolve()
    target = (audio_dir / Path(file_name).name).resolve()
    if not target.exists() or target.parent != audio_dir:
        raise HTTPException(status_code=404, detail="Audio fixture not found")
    return Response(content=target.read_bytes(), media_type="audio/wav")
