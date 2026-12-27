"""Question-limit service around an :class:`AIProvider`."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import TYPE_CHECKING

from company.ai.provider import AIContext, AIProvider

if TYPE_CHECKING:
    from company.api.storage import Storage

DEFAULT_QUESTION = "What is currently relevant in this dataset?"
DEFAULT_QUESTION_LIMIT = 5


@dataclass
class AIAnswer:
    """Answer plus the per-conversation question budget state."""

    answer: str
    sources: list[str]
    grounded: bool
    question_count: int
    question_limit: int
    remaining: int


class QuestionLimitExceeded(Exception):
    """Raised when a conversation has used all of its non-default questions."""

    def __init__(self, limit: int, count: int) -> None:
        self.limit = limit
        self.count = count
        super().__init__(f"question limit reached ({count}/{limit})")


class AIService:
    """Counts non-default questions per conversation; default questions are free.

    Without a store, counts live in memory (direct unit-test semantics). With a
    store, the conversation's ``question_count`` row is the source of truth and
    the question is reserved there BEFORE the provider is called; the
    reservation is released if the provider raises.
    """

    def __init__(
        self,
        provider: AIProvider,
        *,
        question_limit: int = DEFAULT_QUESTION_LIMIT,
        store: "Storage | None" = None,
    ) -> None:
        self.provider = provider
        self.question_limit = int(question_limit)
        self.store = store
        self._lock = threading.Lock()
        self._counts: dict[str, int] = {}

    def remaining(self, conversation_id: str) -> int:
        if self.store is not None:
            conversation = self.store.get_conversation(conversation_id)
            if conversation is None:
                return max(self.question_limit, 0)
            count = int(conversation.get("question_count", 0))
            limit = int(conversation.get("question_limit", self.question_limit))
            return max(limit - count, 0)
        with self._lock:
            count = self._counts.get(conversation_id, 0)
        return max(self.question_limit - count, 0)

    def ask(
        self,
        conversation_id: str,
        question: str,
        context: AIContext,
        *,
        is_default: bool = False,
        dataset_id: str | None = None,
        account_id: str = "user1",
    ) -> AIAnswer:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must not be blank")
        cleaned = question.strip()

        if self.store is not None:
            return self._ask_with_store(
                conversation_id,
                cleaned,
                context,
                is_default=is_default,
                dataset_id=dataset_id,
                account_id=account_id,
            )

        with self._lock:
            count = self._counts.get(conversation_id, 0)
            if not is_default:
                if count >= self.question_limit:
                    raise QuestionLimitExceeded(self.question_limit, count)
                count += 1
                self._counts[conversation_id] = count

        provider_answer = self.provider.answer(cleaned, context)
        return AIAnswer(
            answer=provider_answer.text,
            sources=list(provider_answer.sources),
            grounded=bool(provider_answer.grounded),
            question_count=count,
            question_limit=self.question_limit,
            remaining=max(self.question_limit - count, 0),
        )

    def _ask_with_store(
        self,
        conversation_id: str,
        question: str,
        context: AIContext,
        *,
        is_default: bool,
        dataset_id: str | None,
        account_id: str = "user1",
    ) -> AIAnswer:
        store = self.store
        assert store is not None
        if is_default:
            count, limit = store.touch_conversation(
                conversation_id, dataset_id, self.question_limit, account_id
            )
            provider_answer = self.provider.answer(question, context)
            store.record_question(
                conversation_id=conversation_id,
                dataset_id=dataset_id,
                question=question,
                answer=provider_answer.text,
                sources=list(provider_answer.sources),
                grounded=bool(provider_answer.grounded),
                is_default=True,
                account_id=account_id,
            )
        else:
            count, limit = store.reserve_question(
                conversation_id, dataset_id, self.question_limit, account_id
            )
            try:
                provider_answer = self.provider.answer(question, context)
            except BaseException:
                store.release_question(conversation_id)
                raise
            store.record_question(
                conversation_id=conversation_id,
                dataset_id=dataset_id,
                question=question,
                answer=provider_answer.text,
                sources=list(provider_answer.sources),
                grounded=bool(provider_answer.grounded),
                is_default=False,
                account_id=account_id,
            )

        return AIAnswer(
            answer=provider_answer.text,
            sources=list(provider_answer.sources),
            grounded=bool(provider_answer.grounded),
            question_count=count,
            question_limit=limit,
            remaining=max(limit - count, 0),
        )
