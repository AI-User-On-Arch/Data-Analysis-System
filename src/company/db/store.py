"""PostgreSQL storage implementation (psycopg v3 + plain SQL)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from company.ai.service import DEFAULT_QUESTION_LIMIT, QuestionLimitExceeded
from company.api.serialization import record_from_stored, serialize_record
from company.api.storage import (
    ConversationNotFoundError,
    DatasetNotFoundError,
    DatasetRecord,
)
from company.db.migrate import apply_migrations, database_url

_DATASET_COLUMNS = (
    "id, account_id, name, created_at, source, raw_rows, clean_rows, columns, "
    "profile, cleaning_log, analysis, chart_specs, charts"
)
_CONVERSATION_COLUMNS = "id, dataset_id, account_id, question_limit, question_count, created_at"
_QUESTION_COLUMNS = (
    "id, conversation_id, dataset_id, account_id, question, answer, sources, "
    "grounded, is_default, created_at"
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    return _now()


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


class PostgresStore:
    """Datasets, conversations and questions persisted in PostgreSQL."""

    def __init__(self, dsn: str | None = None) -> None:
        self.dsn = dsn or database_url()

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def ensure_schema(self) -> None:
        """Apply the idempotent migration (safe to call repeatedly)."""
        with self._connect() as conn:
            apply_migrations(conn)

    # -- datasets ----------------------------------------------------------

    def add(self, record: DatasetRecord) -> None:
        payload = serialize_record(record)
        with self._connect() as conn:
            conn.execute(
                f"""
                INSERT INTO datasets ({_DATASET_COLUMNS})
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (id) DO UPDATE SET
                    account_id = EXCLUDED.account_id,
                    name = EXCLUDED.name,
                    created_at = EXCLUDED.created_at,
                    source = EXCLUDED.source,
                    raw_rows = EXCLUDED.raw_rows,
                    clean_rows = EXCLUDED.clean_rows,
                    columns = EXCLUDED.columns,
                    profile = EXCLUDED.profile,
                    cleaning_log = EXCLUDED.cleaning_log,
                    analysis = EXCLUDED.analysis,
                    chart_specs = EXCLUDED.chart_specs,
                    charts = EXCLUDED.charts
                """,
                (
                    payload["id"],
                    payload["account_id"],
                    payload["name"],
                    _as_datetime(payload["created_at"]),
                    payload["source"],
                    Jsonb(payload["raw_rows"]),
                    Jsonb(payload["clean_rows"]),
                    Jsonb(payload["columns"]),
                    Jsonb(payload["profile"]),
                    Jsonb(payload["cleaning_log"]),
                    Jsonb(payload["analysis"]),
                    Jsonb(payload["chart_specs"]),
                    Jsonb(payload["charts"]),
                ),
            )

    def get(self, dataset_id: str, account_id: str | None = None) -> DatasetRecord | None:
        query = f"SELECT {_DATASET_COLUMNS} FROM datasets WHERE id = %s"
        params: list[Any] = [dataset_id]
        if account_id is not None:
            query += " AND account_id = %s"
            params.append(account_id)
        with self._connect() as conn:
            row = conn.execute(query, params).fetchone()
        if row is None:
            return None
        return record_from_stored(row)

    def list_all(self, account_id: str | None = None) -> list[DatasetRecord]:
        query = f"SELECT {_DATASET_COLUMNS} FROM datasets"
        params: list[Any] = []
        if account_id is not None:
            query += " WHERE account_id = %s"
            params.append(account_id)
        query += " ORDER BY created_at ASC, id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [record_from_stored(row) for row in rows]

    # -- conversations and questions --------------------------------------

    def _check_conversation_owner(
        self,
        conn: psycopg.Connection,
        conversation_id: str,
        dataset_id: str | None,
        account_id: str,
    ) -> bool:
        """Return True when the conversation exists (and belongs to us)."""
        existing = conn.execute(
            "SELECT account_id, dataset_id FROM conversations WHERE id = %s",
            (conversation_id,),
        ).fetchone()
        if existing is None:
            return False
        if existing["account_id"] != account_id or existing["dataset_id"] != dataset_id:
            raise ConversationNotFoundError(conversation_id)
        return True

    def _create_conversation_if_missing(
        self,
        conn: psycopg.Connection,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> None:
        if self._check_conversation_owner(conn, conversation_id, dataset_id, account_id):
            return
        if dataset_id is not None:
            dataset_row = conn.execute(
                "SELECT account_id FROM datasets WHERE id = %s",
                (dataset_id,),
            ).fetchone()
            if dataset_row is None or dataset_row["account_id"] != account_id:
                raise DatasetNotFoundError(dataset_id)
        try:
            cur = conn.execute(
                """
                INSERT INTO conversations
                    (id, dataset_id, account_id, question_limit, question_count, created_at)
                VALUES (%s, %s, %s, %s, 0, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (conversation_id, dataset_id, account_id, int(question_limit), _now()),
            )
        except psycopg.errors.ForeignKeyViolation as exc:
            raise DatasetNotFoundError(str(dataset_id)) from exc
        if cur.rowcount == 0:
            self._check_conversation_owner(conn, conversation_id, dataset_id, account_id)

    def touch_conversation(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> tuple[int, int]:
        with self._connect() as conn:
            self._create_conversation_if_missing(
                conn, conversation_id, dataset_id, question_limit, account_id
            )
            row = conn.execute(
                "SELECT question_count, question_limit FROM conversations WHERE id = %s",
                (conversation_id,),
            ).fetchone()
        return int(row["question_count"]), int(row["question_limit"])

    def reserve_question(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> tuple[int, int]:
        with self._connect() as conn:
            self._create_conversation_if_missing(
                conn, conversation_id, dataset_id, question_limit, account_id
            )
            row = conn.execute(
                "SELECT question_count, question_limit FROM conversations WHERE id = %s FOR UPDATE",
                (conversation_id,),
            ).fetchone()
            limit = int(row["question_limit"])
            count = int(row["question_count"])
            if count >= limit:
                raise QuestionLimitExceeded(limit, count)
            updated = conn.execute(
                "UPDATE conversations SET question_count = question_count + 1 "
                "WHERE id = %s RETURNING question_count",
                (conversation_id,),
            ).fetchone()
        return int(updated["question_count"]), limit

    def release_question(self, conversation_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE conversations "
                "SET question_count = GREATEST(question_count - 1, 0) "
                "WHERE id = %s",
                (conversation_id,),
            )

    def record_question(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question: str,
        answer: str,
        sources: list[str],
        grounded: bool,
        is_default: bool,
        account_id: str = "user1",
    ) -> int:
        with self._connect() as conn:
            self._create_conversation_if_missing(
                conn,
                conversation_id,
                dataset_id,
                DEFAULT_QUESTION_LIMIT,
                account_id,
            )
            row = conn.execute(
                """
                INSERT INTO questions
                    (conversation_id, dataset_id, account_id, question, answer,
                     sources, grounded, is_default, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    conversation_id,
                    dataset_id,
                    account_id,
                    question,
                    answer,
                    Jsonb(list(sources)),
                    bool(grounded),
                    bool(is_default),
                    _now(),
                ),
            ).fetchone()
        return int(row["id"])

    def get_conversation(
        self, conversation_id: str, account_id: str | None = None
    ) -> dict[str, Any] | None:
        query = f"SELECT {_CONVERSATION_COLUMNS} FROM conversations WHERE id = %s"
        params: list[Any] = [conversation_id]
        if account_id is not None:
            query += " AND account_id = %s"
            params.append(account_id)
        with self._connect() as conn:
            row = conn.execute(query, params).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "dataset_id": row["dataset_id"],
            "account_id": row["account_id"],
            "question_limit": int(row["question_limit"]),
            "question_count": int(row["question_count"]),
            "created_at": _iso(row["created_at"]),
        }

    def list_questions(
        self, conversation_id: str, account_id: str | None = None
    ) -> list[dict[str, Any]]:
        query = f"SELECT {_QUESTION_COLUMNS} FROM questions WHERE conversation_id = %s"
        params: list[Any] = [conversation_id]
        if account_id is not None:
            query += " AND account_id = %s"
            params.append(account_id)
        query += " ORDER BY id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "id": int(row["id"]),
                "conversation_id": row["conversation_id"],
                "dataset_id": row["dataset_id"],
                "account_id": row["account_id"],
                "question": row["question"],
                "answer": row["answer"],
                "sources": list(row["sources"] or []),
                "grounded": bool(row["grounded"]),
                "is_default": bool(row["is_default"]),
                "created_at": _iso(row["created_at"]),
            }
            for row in rows
        ]
