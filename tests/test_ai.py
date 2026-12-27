"""Tests for the AI provider interface, stub provider and AI service."""

import json
import re

import pandas as pd
import pytest

from company.ai.provider import AIContext, ProviderAnswer
from company.ai.service import (
    DEFAULT_QUESTION,
    DEFAULT_QUESTION_LIMIT,
    AIAnswer,
    AIService,
    QuestionLimitExceeded,
)
from company.ai.stub import StubAIProvider
from company.analyze.analyzer import analyze


@pytest.fixture
def ai_frame():
    return pd.DataFrame(
        {
            "region": ["North", "North", "South", "East"],
            "units": [10, 20, 30, 40],
            "price": [1.5, None, 2.5, 4.0],
        }
    )


def _ctx(frame, name="unit_demo"):
    return AIContext(dataset_name=name, frame=frame, analysis=analyze(frame))


def _ask(provider, context, question):
    ans = provider.answer(question, context)
    assert isinstance(ans, ProviderAnswer)
    assert isinstance(ans.text, str) and ans.text.strip()
    assert isinstance(ans.grounded, bool)
    assert isinstance(ans.sources, list)
    json.dumps(ans.sources)
    return ans


def _sentences(text):
    return [part for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def _assert_bullet_answer(text, *, min_bullets=2, max_bullets=5):
    """Multi-fact answers: lead line ending with ':' + '- Label: value' bullets."""
    lines = text.strip().splitlines()
    assert len(lines) >= 1 + min_bullets, text
    assert lines[0].endswith(":") and not lines[0].startswith("- "), text
    bullets = lines[1:]
    assert min_bullets <= len(bullets) <= max_bullets, (text, bullets)
    for bullet in bullets:
        assert bullet.startswith("- "), (text, bullet)
        assert re.match(r"^- [^:]+: .+", bullet), (text, bullet)
    return bullets


def _assert_human_sources(sources):
    assert all(isinstance(source, str) and source.strip() for source in sources)
    for source in sources:
        assert ":" not in source, f"code-like source key: {source!r}"
        assert "_" not in source, f"code-like source key: {source!r}"


def _assert_no_raw_dump(text):
    lower = text.lower()
    for marker in ("numeric (", "categorical (", "datetime (", "dtype", "column:", "frame:"):
        assert marker not in lower, f"raw dump {marker!r} in answer: {text!r}"


# ---------------------------------------------------------------------------
# stub provider answers from real data
# ---------------------------------------------------------------------------


def test_stub_provider_basics(ai_frame):
    provider = StubAIProvider()
    assert provider.name == "stub"
    ctx = _ctx(ai_frame)

    overview = _ask(provider, ctx, DEFAULT_QUESTION)
    assert overview.grounded is True
    assert "4" in overview.text

    rows = _ask(provider, ctx, "How many rows are there?")
    assert rows.grounded is True
    assert "4" in rows.text

    mean = _ask(provider, ctx, "What is the mean of units?")
    assert mean.grounded is True
    assert "25" in mean.text

    maximum = _ask(provider, ctx, "What is the maximum of units?")
    assert maximum.grounded is True
    assert "40" in maximum.text

    minimum = _ask(provider, ctx, "What is the minimum of units?")
    assert minimum.grounded is True
    assert "10" in minimum.text

    total = _ask(provider, ctx, "What is the sum of units?")
    assert total.grounded is True
    assert "100" in total.text


def test_stub_provider_distribution_and_missing(ai_frame):
    provider = StubAIProvider()
    ctx = _ctx(ai_frame)

    dist = _ask(provider, ctx, "What is the distribution of region?")
    assert dist.grounded is True
    assert "North" in dist.text
    assert "2" in dist.text

    missing = _ask(provider, ctx, "Which columns have missing data?")
    assert missing.grounded is True
    assert "price" in missing.text.lower()
    assert "1" in missing.text


def test_stub_provider_unknown_question_is_honest(ai_frame):
    provider = StubAIProvider()
    ctx = _ctx(ai_frame)
    ans = _ask(provider, ctx, "Who won the 1998 World Cup?")
    assert ans.grounded is False
    lower = ans.text.lower()
    assert any(
        token in lower
        for token in (
            "can't",
            "cannot",
            "can not",
            "unable",
            "not able",
            "don't have",
            "no data",
            "not enough",
        )
    ), f"expected honest refusal, got: {ans.text!r}"
    assert 1 <= len(_sentences(ans.text)) <= 2
    _assert_no_raw_dump(ans.text)
    _assert_human_sources(ans.sources)


def test_stub_default_answer_is_concise_human_prose(ai_frame):
    provider = StubAIProvider()
    ctx = _ctx(ai_frame)
    overview = _ask(provider, ctx, DEFAULT_QUESTION)
    assert overview.grounded is True
    bullets = _assert_bullet_answer(overview.text, min_bullets=2, max_bullets=4)
    assert any("Total units: 100" in bullet for bullet in bullets), overview.text
    assert any("Average per row: 25" in bullet for bullet in bullets), overview.text
    _assert_no_raw_dump(overview.text)
    assert overview.sources and "Dataset overview" in overview.sources
    _assert_human_sources(overview.sources)
    assert "4" in overview.text


def test_stub_answers_format_numbers_and_use_human_sources():
    provider = StubAIProvider()
    frame = pd.DataFrame(
        {
            "region": ["North", "North", "South", "East"],
            "revenue": [1234.5, 2345.5, 3456.5, 4567.5],
            "price": [1.5, None, 2.5, 4.0],
        }
    )
    ctx = _ctx(frame, name="money_demo")

    overview = _ask(provider, ctx, DEFAULT_QUESTION)
    assert overview.grounded is True
    _assert_bullet_answer(overview.text, min_bullets=2, max_bullets=4)
    assert "11,604.00" in overview.text
    assert "2,901.00" in overview.text
    _assert_no_raw_dump(overview.text)
    _assert_human_sources(overview.sources)

    mean = _ask(provider, ctx, "What is the mean of revenue?")
    assert mean.grounded is True
    assert "\n" not in mean.text
    assert 1 <= len(_sentences(mean.text)) <= 2
    assert "2,901.00" in mean.text
    assert "1,234.50" in mean.text and "4,567.50" in mean.text
    _assert_human_sources(mean.sources)

    total = _ask(provider, ctx, "What is the sum of revenue?")
    assert total.grounded is True
    assert "\n" not in total.text
    assert 1 <= len(_sentences(total.text)) <= 2
    assert "11,604.00" in total.text
    _assert_human_sources(total.sources)


def test_stub_other_intents_are_natural_sentences_with_real_values(ai_frame):
    provider = StubAIProvider()
    ctx = _ctx(ai_frame)
    cases = [
        ("How many rows are there?", ("4",)),
        ("What is the mean of units?", ("25", "10", "40")),
        ("What is the maximum of units?", ("40",)),
        ("What is the minimum of units?", ("10",)),
        ("What is the sum of units?", ("100",)),
        ("What is the distribution of region?", ("North", "2", "50")),
        ("Which columns have missing data?", ("Price", "1")),
    ]
    for question, expected in cases:
        ans = _ask(provider, ctx, question)
        assert ans.grounded is True, question
        # Single-fact intents stay one plain sentence (no bullet newlines).
        assert "\n" not in ans.text, (question, ans.text)
        assert 1 <= len(_sentences(ans.text)) <= 2, (question, ans.text)
        assert ans.text.strip().endswith((".", "!", "?")), (question, ans.text)
        _assert_no_raw_dump(ans.text)
        for token in expected:
            assert token in ans.text, (question, token, ans.text)
        assert ans.sources, question
        _assert_human_sources(ans.sources)


def test_stub_demo_broad_intents_are_data_backed_and_descending():
    from company.clean.cleaner import clean_frame
    from company.sample_data.generator import generate_demo_frame

    frame = clean_frame(generate_demo_frame(seed=42)).frame
    ctx = _ctx(frame, name="demo")
    provider = StubAIProvider()

    def check(question, *expected, source_part=None, bullets=False):
        ans = _ask(provider, ctx, question)
        assert ans.grounded is True, (question, ans.text)
        if bullets:
            _assert_bullet_answer(ans.text, min_bullets=2, max_bullets=5)
        else:
            # Single-fact intents stay one plain sentence.
            assert "\n" not in ans.text, (question, ans.text)
            assert 1 <= len(_sentences(ans.text)) <= 2, (question, ans.text)
            assert ans.text.strip().endswith((".", "!", "?")), (question, ans.text)
        _assert_no_raw_dump(ans.text)
        assert ans.sources, question
        _assert_human_sources(ans.sources)
        if source_part:
            assert any(source_part in source for source in ans.sources), (
                question,
                ans.sources,
            )
        positions = []
        for token in expected:
            assert token in ans.text, (question, token, ans.text)
            positions.append(ans.text.index(token))
        assert positions == sorted(positions), (question, ans.text)
        return ans

    # Top-N ranking must be descending by value (multi-fact -> bullets).
    check(
        "What are the top 3 regions by revenue?",
        "West",
        "173,538.27",
        "South",
        "154,625.18",
        "North",
        "142,164.95",
        source_part="Revenue by Region",
        bullets=True,
    )
    check(
        "What are the top 5 categories by units?",
        "Hardware",
        "3,465",
        "Services",
        "1,533",
        "Software",
        "850",
        source_part="Units by Category",
        bullets=True,
    )
    # Best / worst group (single fact -> plain sentence)
    check(
        "Which region has the highest revenue?",
        "West",
        "173,538.27",
        source_part="Revenue by Region",
    )
    check(
        "Which region has the lowest revenue?",
        "Unknown",
        "2,727.94",
        source_part="Revenue by Region",
    )
    check(
        "What is the best category by revenue?",
        "Services",
        "316,757.16",
        source_part="Revenue by Category",
    )
    check(
        "What is the worst category by revenue?",
        "Unknown",
        "3,655.29",
        source_part="Revenue by Category",
    )
    # Group comparison (multi-fact -> bullets)
    check(
        "Compare North and South revenue.",
        "North",
        "142,164.95",
        "South",
        "154,625.18",
        "1.09",
        source_part="Revenue comparison",
        bullets=True,
    )
    # Trend, outliers, correlation, quality (multi-fact -> bullets)
    check(
        "What is the trend of revenue?",
        "43,451.17",
        "76,898.62",
        "77.0%",
        source_part="Revenue trend",
        bullets=True,
    )
    check(
        "Show outliers in revenue.",
        "12 outlier",
        "4.1%",
        "9.72",
        "13,093.19",
        bullets=True,
    )
    check(
        "What is the correlation between revenue and unit price?",
        "strong positive correlation",
        "r = 0.77",
        "n = 294",
        source_part="Correlations",
        bullets=True,
    )
    check(
        "How is the data quality?",
        "294 rows",
        "8 columns",
        "no missing",
        "no duplicate",
        source_part="Column profile",
        bullets=True,
    )
    # Filtered group questions (multi-fact -> bullets)
    check(
        "What is the revenue for North?",
        "North",
        "142,164.95",
        "84 rows",
        source_part="Revenue for North",
        bullets=True,
    )
    check(
        "What is the mean revenue for North?",
        "North",
        "1,692.44",
        "84 rows",
        source_part="Revenue for North",
        bullets=True,
    )
    check(
        "Which category has the most rows?",
        "Hardware",
        "170",
        source_part="Record count by Category",
    )


# ---------------------------------------------------------------------------
# service: default question free, limit enforcement, isolation
# ---------------------------------------------------------------------------


class FakeProvider:
    name = "fake"

    def __init__(self):
        self.calls = []

    def answer(self, question, context):
        self.calls.append((question, context))
        return ProviderAnswer(
            text=f"answered {question} for {context.dataset_name}",
            sources=["frame"],
            grounded=True,
        )


def test_constants():
    assert DEFAULT_QUESTION == "What is currently relevant in this dataset?"
    assert DEFAULT_QUESTION_LIMIT == 5


def test_service_default_question_is_free_unlimited(ai_frame):
    provider = FakeProvider()
    svc = AIService(provider, question_limit=2)
    ctx = _ctx(ai_frame)
    for _ in range(6):
        ans = svc.ask("c1", DEFAULT_QUESTION, ctx, is_default=True)
        assert isinstance(ans, AIAnswer)
        assert ans.answer
        assert ans.grounded is True
        assert ans.question_count == 0
        assert ans.question_limit == 2
        assert ans.remaining == 2
    assert len(provider.calls) == 6
    assert svc.remaining("c1") == 2


def test_service_default_limit_and_sixth_question_raises(ai_frame):
    provider = FakeProvider()
    svc = AIService(provider)
    ctx = _ctx(ai_frame)
    for i in range(1, 6):
        ans = svc.ask("conv", f"question number {i}", ctx)
        assert ans.question_count == i
        assert ans.question_limit == 5
        assert ans.remaining == 5 - i
    with pytest.raises(QuestionLimitExceeded) as exc:
        svc.ask("conv", "question number 6", ctx)
    assert exc.value.limit == 5
    assert exc.value.count == 5
    assert len(provider.calls) == 5


def test_service_custom_limit_exhaustion(ai_frame):
    provider = FakeProvider()
    svc = AIService(provider, question_limit=2)
    ctx = _ctx(ai_frame)
    a1 = svc.ask("c1", "first question", ctx)
    assert (a1.question_count, a1.question_limit, a1.remaining) == (1, 2, 1)
    assert a1.answer == "answered first question for unit_demo"
    assert a1.sources == ["frame"] and a1.grounded is True

    a2 = svc.ask("c1", "second question", ctx)
    assert (a2.question_count, a2.question_limit, a2.remaining) == (2, 2, 0)

    with pytest.raises(QuestionLimitExceeded) as exc:
        svc.ask("c1", "third question", ctx)
    assert exc.value.limit == 2
    assert exc.value.count == 2
    assert len(provider.calls) == 2
    assert svc.remaining("c1") == 0


def test_service_conversations_isolated(ai_frame):
    provider = FakeProvider()
    svc = AIService(provider, question_limit=1)
    ctx = _ctx(ai_frame)
    svc.ask("a", "q1", ctx)
    with pytest.raises(QuestionLimitExceeded):
        svc.ask("a", "q2", ctx)
    other = svc.ask("b", "q1", ctx)
    assert other.question_count == 1 and other.remaining == 0
    assert svc.remaining("a") == 0
    assert svc.remaining("never-seen") == 1


def test_service_blank_question_raises_value_error(ai_frame):
    provider = FakeProvider()
    svc = AIService(provider)
    ctx = _ctx(ai_frame)
    with pytest.raises(ValueError):
        svc.ask("c1", "   ", ctx)
    with pytest.raises(ValueError):
        svc.ask("c1", "", ctx)
    assert len(provider.calls) == 0
    assert svc.remaining("c1") == 5


def test_service_with_stub_provider_real_numbers(ai_frame):
    svc = AIService(StubAIProvider(), question_limit=3)
    ctx = _ctx(ai_frame)
    ans = svc.ask("conv", "How many rows are there?", ctx)
    assert "4" in ans.answer
    assert ans.grounded is True
    assert (ans.question_count, ans.question_limit, ans.remaining) == (1, 3, 2)

    default_ans = svc.ask("conv", DEFAULT_QUESTION, ctx, is_default=True)
    assert default_ans.grounded is True
    assert (default_ans.question_count, default_ans.remaining) == (1, 2)
