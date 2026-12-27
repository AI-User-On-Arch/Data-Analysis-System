"""Storage protocol, dataset record, and the in-memory store."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol, runtime_checkable

import pandas as pd

from company.ai.service import DEFAULT_QUESTION_LIMIT, QuestionLimitExceeded
from company.analyze.analyzer import AnalysisResult
from company.clean.cleaner import CleaningAction
from company.ingest.reader import IngestResult
from company.profile.profiler import DataProfile


class DatasetNotFoundError(Exception):
    """Raised when a conversation references a dataset that is not stored."""

    def __init__(self, dataset_id: str) -> None:
        self.dataset_id = dataset_id
        super().__init__(f"dataset not found: {dataset_id}")


class ConversationNotFoundError(Exception):
    """Raised when a conversation id belongs to another account or dataset."""

    def __init__(self, conversation_id: str) -> None:
        self.conversation_id = conversation_id
        super().__init__(f"conversation not found: {conversation_id}")


@dataclass
class DatasetRecord:
    """Everything computed for one ingested dataset."""

    id: str
    name: str
    created_at: str
    frame: pd.DataFrame
    ingest: IngestResult
    profile: DataProfile
    clean: list[CleaningAction]
    clean_frame: pd.DataFrame
    analysis: AnalysisResult
    charts: list[dict[str, Any]]
    account_id: str = "user1"


@runtime_checkable
class Storage(Protocol):
    """Dataset + conversation/question persistence contract."""

    def add(self, record: DatasetRecord) -> None: ...

    def get(self, dataset_id: str, account_id: str | None = None) -> DatasetRecord | None: ...

    def list_all(self, account_id: str | None = None) -> list[DatasetRecord]: ...

    def touch_conversation(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> tuple[int, int]: ...

    def reserve_question(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> tuple[int, int]: ...

    def release_question(self, conversation_id: str) -> None: ...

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
    ) -> int: ...

    def get_conversation(
        self, conversation_id: str, account_id: str | None = None
    ) -> dict[str, Any] | None: ...

    def list_questions(
        self, conversation_id: str, account_id: str | None = None
    ) -> list[dict[str, Any]]: ...


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class InMemoryStore:
    """Thread-safe in-memory datasets, conversations and questions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, DatasetRecord] = {}
        self._conversations: dict[str, dict[str, Any]] = {}
        self._questions: list[dict[str, Any]] = []
        self._question_seq = 0

    # -- datasets ----------------------------------------------------------

    def add(self, record: DatasetRecord) -> None:
        with self._lock:
            self._records[record.id] = record

    def get(self, dataset_id: str, account_id: str | None = None) -> DatasetRecord | None:
        with self._lock:
            record = self._records.get(dataset_id)
            if record is None:
                return None
            if account_id is not None and record.account_id != account_id:
                return None
            return record

    def list_all(self, account_id: str | None = None) -> list[DatasetRecord]:
        with self._lock:
            records = list(self._records.values())
        if account_id is None:
            return records
        return [record for record in records if record.account_id == account_id]

    # -- conversations and questions --------------------------------------

    def _ensure_conversation_locked(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> dict[str, Any]:
        conversation = self._conversations.get(conversation_id)
        if conversation is not None:
            if (
                conversation.get("account_id") != account_id
                or conversation.get("dataset_id") != dataset_id
            ):
                raise ConversationNotFoundError(conversation_id)
            return conversation
        if dataset_id is not None:
            record = self._records.get(dataset_id)
            if record is None or record.account_id != account_id:
                raise DatasetNotFoundError(dataset_id)
        conversation = {
            "id": conversation_id,
            "dataset_id": dataset_id,
            "account_id": account_id,
            "question_limit": int(question_limit),
            "question_count": 0,
            "created_at": _now_iso(),
        }
        self._conversations[conversation_id] = conversation
        return conversation

    def touch_conversation(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> tuple[int, int]:
        with self._lock:
            conv = self._ensure_conversation_locked(
                conversation_id, dataset_id, question_limit, account_id
            )
            return int(conv["question_count"]), int(conv["question_limit"])

    def reserve_question(
        self,
        conversation_id: str,
        dataset_id: str | None,
        question_limit: int,
        account_id: str = "user1",
    ) -> tuple[int, int]:
        with self._lock:
            conv = self._ensure_conversation_locked(
                conversation_id, dataset_id, question_limit, account_id
            )
            limit = int(conv["question_limit"])
            count = int(conv["question_count"])
            if count >= limit:
                raise QuestionLimitExceeded(limit, count)
            count += 1
            conv["question_count"] = count
            return count, limit

    def release_question(self, conversation_id: str) -> None:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if conv is not None and int(conv["question_count"]) > 0:
                conv["question_count"] = int(conv["question_count"]) - 1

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
        with self._lock:
            self._ensure_conversation_locked(
                conversation_id, dataset_id, DEFAULT_QUESTION_LIMIT, account_id
            )
            self._question_seq += 1
            self._questions.append(
                {
                    "id": self._question_seq,
                    "conversation_id": conversation_id,
                    "dataset_id": dataset_id,
                    "account_id": account_id,
                    "question": question,
                    "answer": answer,
                    "sources": list(sources),
                    "grounded": bool(grounded),
                    "is_default": bool(is_default),
                    "created_at": _now_iso(),
                }
            )
            return self._question_seq

    def get_conversation(
        self, conversation_id: str, account_id: str | None = None
    ) -> dict[str, Any] | None:
        with self._lock:
            conv = self._conversations.get(conversation_id)
            if conv is None:
                return None
            if account_id is not None and conv.get("account_id") != account_id:
                return None
            return dict(conv)

    def list_questions(
        self, conversation_id: str, account_id: str | None = None
    ) -> list[dict[str, Any]]:
        with self._lock:
            return [
                dict(item)
                for item in self._questions
                if item["conversation_id"] == conversation_id
                and (account_id is None or item.get("account_id") == account_id)
            ]


def __getattr__(name: str) -> Any:
    """Lazily expose :class:`company.db.store.PostgresStore` here as well."""
    if name == "PostgresStore":
        from company.db.store import PostgresStore

        return PostgresStore
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
