import json
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fraudcapstone.models import AuditEvent, CaseRecord


class CaseStore:
    """SQLite-backed case store with an append-only audit table.

    This is intentionally small and dependency-free for the case study. The audit table has
    database triggers that reject UPDATE and DELETE operations, preserving an immutable trail.
    """

    def __init__(self, db_path: str = "./fraudcapstone.db") -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    case_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                BEFORE UPDATE ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'audit events are append-only');
                END
                """
            )
            self._conn.execute(
                """
                CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                BEFORE DELETE ON audit_events
                BEGIN
                    SELECT RAISE(ABORT, 'audit events are append-only');
                END
                """
            )

    def create_case(self, case: CaseRecord, actor: str) -> CaseRecord:
        with self._lock, self._conn:
            existing = self._conn.execute(
                "SELECT case_id FROM cases WHERE case_id = ?", (case.case_id,)
            ).fetchone()
            if existing:
                raise ValueError(f"case {case.case_id} already exists")
            self._conn.execute(
                "INSERT INTO cases(case_id,status,payload,created_at,updated_at) VALUES(?,?,?,?,?)",
                (
                    case.case_id,
                    case.status.value,
                    case.model_dump_json(),
                    case.created_at.isoformat(),
                    case.updated_at.isoformat(),
                ),
            )
        self.record_audit(
            case.case_id,
            actor,
            "case_created",
            {"status": case.status.value, "customer_id": case.submission.customer_id},
        )
        return case

    def save_case(self, case: CaseRecord, actor: str, event_type: str, payload: dict[str, Any]) -> None:
        case.updated_at = datetime.now(UTC)
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE cases SET status=?, payload=?, updated_at=? WHERE case_id=?",
                (case.status.value, case.model_dump_json(), case.updated_at.isoformat(), case.case_id),
            )
        self.record_audit(case.case_id, actor, event_type, payload)

    def get_case(self, case_id: str) -> CaseRecord | None:
        with self._lock:
            row = self._conn.execute("SELECT payload FROM cases WHERE case_id=?", (case_id,)).fetchone()
        if not row:
            return None
        return CaseRecord.model_validate_json(row["payload"])

    def list_cases(self) -> list[CaseRecord]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM cases ORDER BY created_at DESC").fetchall()
        return [CaseRecord.model_validate_json(row["payload"]) for row in rows]

    def record_audit(
        self, case_id: str, actor: str, event_type: str, payload: dict[str, Any]
    ) -> AuditEvent:
        created_at = datetime.now(UTC)
        encoded = json.dumps(payload, default=str, sort_keys=True)
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO audit_events(case_id,actor,event_type,payload,created_at) VALUES(?,?,?,?,?)",
                (case_id, actor, event_type, encoded, created_at.isoformat()),
            )
            event_id = int(cur.lastrowid)
        return AuditEvent(
            event_id=event_id,
            case_id=case_id,
            actor=actor,
            event_type=event_type,
            payload=payload,
            created_at=created_at,
        )

    def list_audit(self, case_id: str) -> list[AuditEvent]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM audit_events WHERE case_id=? ORDER BY event_id ASC", (case_id,)
            ).fetchall()
        return [
            AuditEvent(
                event_id=row["event_id"],
                case_id=row["case_id"],
                actor=row["actor"],
                event_type=row["event_type"],
                payload=json.loads(row["payload"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def close(self) -> None:
        with self._lock:
            self._conn.close()
