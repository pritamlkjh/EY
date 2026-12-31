from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventStore:
    """SQLite-backed append-only event log, evidence registry, and turn telemetry store."""

    def __init__(self, db_path: str | Path = "data/navigator.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    pack_id TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT 'hi-en',
                    business_name TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    turn_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    turn_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    text TEXT NOT NULL,
                    language TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS evidence (
                    evidence_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    quality_status TEXT NOT NULL,
                    quality_metrics_json TEXT NOT NULL,
                    extracted_fields_json TEXT NOT NULL,
                    verbatim_text TEXT NOT NULL,
                    has_conflict INTEGER NOT NULL DEFAULT 0,
                    stored_path TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS escalations (
                    ticket_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    reason_code TEXT NOT NULL,
                    title TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    ticket_json TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS telemetry (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    turn_id INTEGER NOT NULL,
                    endpoint TEXT NOT NULL,
                    stage_ms_json TEXT NOT NULL,
                    total_ms REAL NOT NULL,
                    cost_usd REAL NOT NULL,
                    cost_inr REAL NOT NULL,
                    provider_mode TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pathway_diffs (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    turn_id INTEGER NOT NULL,
                    diff_json TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                """
            )

    def create_session(self, pack_id: str, language: str = "hi-en", business_name: str = "") -> str:
        session_id = f"sess_{uuid.uuid4().hex[:10]}"
        now = _now()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?)",
                (session_id, pack_id, language, business_name, now, now),
            )
        self.append_event(
            session_id,
            0,
            "SESSION_CREATED",
            {"pack_id": pack_id, "language": language, "business_name": business_name},
        )
        return session_id

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
            return dict(row) if row else None

    def list_sessions(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def update_session_meta(self, session_id: str, language: str | None = None, business_name: str | None = None) -> None:
        now = _now()
        with self._connect() as conn:
            if language:
                conn.execute(
                    "UPDATE sessions SET language = ?, updated_at = ? WHERE session_id = ?",
                    (language, now, session_id),
                )
            if business_name is not None:
                conn.execute(
                    "UPDATE sessions SET business_name = ?, updated_at = ? WHERE session_id = ?",
                    (business_name, now, session_id),
                )

    def next_turn_id(self, session_id: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT MAX(turn_id) AS m FROM events WHERE session_id = ?", (session_id,)
            ).fetchone()
            return int((row["m"] or 0)) + 1

    def append_event(
        self, session_id: str, turn_id: int, event_type: str, payload: dict[str, Any]
    ) -> str:
        event_id = f"evt_{uuid.uuid4().hex[:10]}"
        now = _now()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO events (event_id, session_id, turn_id, event_type, payload_json, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                (event_id, session_id, turn_id, event_type, json.dumps(payload), now),
            )
            conn.execute("UPDATE sessions SET updated_at = ? WHERE session_id = ?", (now, session_id))
        return event_id

    def get_events(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE session_id = ? ORDER BY seq ASC", (session_id,)
            ).fetchall()
            return [
                {**dict(r), "payload": json.loads(r["payload_json"])}
                for r in rows
            ]

    def add_message(
        self,
        session_id: str,
        turn_id: int,
        role: str,
        text: str,
        language: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        msg_id = f"msg_{uuid.uuid4().hex[:10]}"
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO messages (message_id, session_id, turn_id, role, text, language, metadata_json, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (msg_id, session_id, turn_id, role, text, language, json.dumps(metadata or {}), _now()),
            )
        return msg_id

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY seq ASC", (session_id,)
            ).fetchall()
            return [
                {**dict(r), "metadata": json.loads(r["metadata_json"])}
                for r in rows
            ]

    def save_evidence(self, record: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO evidence (
                    evidence_id, session_id, doc_type, file_name, mime_type, quality_status,
                    quality_metrics_json, extracted_fields_json, verbatim_text, has_conflict,
                    stored_path, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record["evidence_id"],
                    record["session_id"],
                    record["doc_type"],
                    record["file_name"],
                    record["mime_type"],
                    record["quality_status"],
                    json.dumps(record.get("quality_metrics", {})),
                    json.dumps(record.get("extracted_fields", [])),
                    record.get("verbatim_text", ""),
                    1 if record.get("has_conflict") else 0,
                    record.get("stored_path", ""),
                    record.get("timestamp", _now()),
                ),
            )

    def mark_evidence_conflict(self, evidence_id: str, has_conflict: bool) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE evidence SET has_conflict = ? WHERE evidence_id = ?",
                (1 if has_conflict else 0, evidence_id),
            )

    def get_evidence(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM evidence WHERE session_id = ? ORDER BY timestamp ASC", (session_id,)
            ).fetchall()
            return [
                {
                    **dict(r),
                    "quality_metrics": json.loads(r["quality_metrics_json"]),
                    "extracted_fields": json.loads(r["extracted_fields_json"]),
                    "has_conflict": bool(r["has_conflict"]),
                }
                for r in rows
            ]

    def save_escalation(self, ticket: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO escalations VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    ticket["ticket_id"],
                    ticket["session_id"],
                    ticket["reason_code"],
                    ticket["title"],
                    ticket["severity"],
                    json.dumps(ticket),
                    ticket.get("created_at", _now()),
                ),
            )

    def get_escalations(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT ticket_json FROM escalations WHERE session_id = ? ORDER BY timestamp ASC",
                (session_id,),
            ).fetchall()
            return [json.loads(r["ticket_json"]) for r in rows]

    def save_diff(self, session_id: str, turn_id: int, diff: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO pathway_diffs (session_id, turn_id, diff_json, timestamp) VALUES (?, ?, ?, ?)",
                (session_id, turn_id, json.dumps(diff), _now()),
            )

    def get_diffs(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT diff_json, turn_id, timestamp FROM pathway_diffs WHERE session_id = ? ORDER BY seq ASC",
                (session_id,),
            ).fetchall()
            return [
                {**json.loads(r["diff_json"]), "turn_id": r["turn_id"], "recorded_at": r["timestamp"]}
                for r in rows
            ]

    def log_telemetry(
        self,
        session_id: str,
        turn_id: int,
        endpoint: str,
        stage_ms: dict[str, float],
        total_ms: float,
        cost_usd: float,
        cost_inr: float,
        provider_mode: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO telemetry (
                    session_id, turn_id, endpoint, stage_ms_json, total_ms, cost_usd, cost_inr, provider_mode, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session_id,
                    turn_id,
                    endpoint,
                    json.dumps(stage_ms),
                    round(total_ms, 2),
                    round(cost_usd, 6),
                    round(cost_inr, 4),
                    provider_mode,
                    _now(),
                ),
            )

    def get_telemetry(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM telemetry WHERE session_id = ? ORDER BY seq ASC", (session_id,)
            ).fetchall()
            return [
                {**dict(r), "stage_ms": json.loads(r["stage_ms_json"])}
                for r in rows
            ]
