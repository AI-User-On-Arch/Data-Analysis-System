"""Deterministic stub knowledge-AI provider.

It answers like a short decision briefing, but every number it prints is computed
from the real frame/analysis in the request context. Questions it cannot answer
from the dataset get an explicit ungrounded fallback.
"""

from __future__ import annotations

import difflib
import math
import re
from typing import Any

import pandas as pd

from company.ai.provider import AIContext, ProviderAnswer

_FALLBACK_TEXT = (
    "I can't answer that from this dataset — I can show totals, column statistics, "
    "category breakdowns, and data quality."
)
_FALLBACK = ProviderAnswer(_FALLBACK_TEXT, [], False)

_DEFAULT_QUESTION_LOWER = "what is currently relevant in this dataset?"

_MISSING_WORDS = ("missing", "null", "nan", "empty value", "blank")
_OVERVIEW_WORDS = (
    "overview",
    "summarize",
    "summary of",
    "currently relevant",
    "what is relevant",
    "tell me about this dataset",
    "what's in this dataset",
    "whats in this dataset",
    "what is in this dataset",
    "key information",
    "relevant information",
)
_UNSUPPORTED_WORDS = (
    "predict",
    "forecast",
    "regression",
    "cluster",
    "root cause",
    "cause of",
)
_COMMON_QUESTION_WORDS = {
    "a",
    "about",
    "across",
    "all",
    "an",
    "and",
    "any",
    "are",
    "around",
    "as",
    "at",
    "average",
    "avg",
    "be",
    "below",
    "best",
    "between",
    "bigger",
    "bottom",
    "by",
    "can",
    "change",
    "changed",
    "changes",
    "column",
    "columns",
    "compare",
    "compared",
    "correlate",
    "correlated",
    "correlation",
    "could",
    "count",
    "data",
    "day",
    "daily",
    "days",
    "describe",
    "did",
    "difference",
    "do",
    "does",
    "duplicate",
    "duplicated",
    "duplicates",
    "each",
    "fewest",
    "first",
    "for",
    "from",
    "give",
    "grew",
    "group",
    "grouped",
    "grow",
    "growth",
    "had",
    "has",
    "have",
    "he",
    "her",
    "higher",
    "highest",
    "how",
    "in",
    "into",
    "is",
    "it",
    "last",
    "largest",
    "leading",
    "least",
    "less",
    "list",
    "lower",
    "lowest",
    "max",
    "maximum",
    "me",
    "mean",
    "median",
    "min",
    "minimum",
    "missing",
    "month",
    "monthly",
    "months",
    "more",
    "most",
    "null",
    "of",
    "on",
    "or",
    "outlier",
    "outliers",
    "over",
    "per",
    "percent",
    "percentage",
    "period",
    "periods",
    "please",
    "quality",
    "quarter",
    "quarterly",
    "rate",
    "record",
    "records",
    "relate",
    "relationship",
    "row",
    "rows",
    "show",
    "smaller",
    "smallest",
    "sum",
    "tell",
    "than",
    "that",
    "the",
    "their",
    "there",
    "these",
    "they",
    "this",
    "those",
    "time",
    "to",
    "top",
    "total",
    "toward",
    "trend",
    "trends",
    "under",
    "value",
    "values",
    "versus",
    "vs",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
    "worst",
    "would",
    "year",
    "yearly",
    "years",
    "you",
}
_GROUP_WORDS = (" by ", " per ", "grouped", "group by", " each ")
_OP_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("mean", ("mean", "average", "avg")),
    ("sum", ("sum", "total")),
    ("max", ("max", "maximum", "highest", "largest")),
    ("min", ("min", "minimum", "lowest", "smallest")),
    ("median", ("median",)),
)
_OP_LABELS = {
    "mean": "average",
    "sum": "total",
    "max": "highest value",
    "min": "lowest value",
    "median": "median",
}
_MONEY_HINTS = (
    "revenue",
    "price",
    "sales",
    "cost",
    "amount",
    "profit",
    "margin",
    "discount",
    "budget",
    "spend",
    "income",
    "fee",
    "salary",
    "payment",
)
_RATIO_HINTS = (
    "price",
    "rate",
    "ratio",
    "pct",
    "percent",
    "score",
    "age",
    "avg",
    "mean",
    "margin",
    "cost",
    "discount",
)
_MEASURE_HINTS = ("revenue", "sales", "amount", "total", "profit", "value", "orders")
_STOP_TOKENS = {
    "the",
    "this",
    "that",
    "these",
    "those",
    "a",
    "an",
    "dataset",
    "data",
    "all",
    "each",
    "any",
    "rows",
    "row",
    "columns",
    "column",
    "fields",
    "field",
    "values",
    "value",
    "records",
    "missing",
    "null",
    "empty",
    "blank",
    "it",
}
_UNKNOWN_COLUMN_PATTERNS = (
    r"(?:mean|average|avg|sum|total|max|maximum|highest|min|minimum|lowest|median|"
    r"distribution|top|breakdown|profile|values|missing|duplicate|null|blank)\s+"
    r"(?:of|for|in|by)\s+(?:the\s+)?(?:column\s+)?['\"]?"
    r"([a-z][a-z0-9_]*(?:\s+[a-z][a-z0-9_]*){0,2})['\"]?",
    r"\b(?:column|field)\s+['\"]?([a-z][a-z0-9_]*(?:\s+[a-z][a-z0-9_]*){0,2})['\"]?",
    r"['\"]?([a-z][a-z0-9_]*(?:\s+[a-z][a-z0-9_]*){0,2})['\"]?\s+(?:column|field)\b",
)


# ---------------------------------------------------------------------------
# formatting helpers


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _is_money(column: str) -> bool:
    lower = str(column).lower()
    return any(hint in lower for hint in _MONEY_HINTS)


def _is_ratio(column: str) -> bool:
    lower = str(column).lower()
    return any(hint in lower for hint in _RATIO_HINTS)


def _fmt(value: Any, column: str = "") -> str:
    number = _to_float(value)
    if number is None:
        if value is None:
            return "n/a"
        return str(value)
    if column and _is_money(column):
        return f"{number:,.2f}"
    if float(number).is_integer():
        return f"{int(number):,}"
    if abs(number) >= 1000:
        return f"{number:,.2f}"
    text = f"{number:,.2f}".rstrip("0").rstrip(".")
    return text or "0"


def _pct(value: Any) -> str:
    number = _to_float(value)
    if number is None:
        return "n/a"
    return f"{number:.1f}%"


def _rows(n: int) -> str:
    return "1 row" if n == 1 else f"{n:,} rows"


def _readable(column: Any) -> str:
    text = re.sub(r"[_\-]+", " ", str(column)).strip()
    text = re.sub(r"\s+", " ", text)
    if not text:
        return ""
    words = []
    for word in text.split(" "):
        if word.lower() in {"id", "ids"}:
            words.append(word.upper())
        else:
            words.append(word[:1].upper() + word[1:])
    return " ".join(words)


def _lower_label(column: Any) -> str:
    return _readable(column).lower()


def _human_date(value: Any) -> str | None:
    if value is None:
        return None
    try:
        ts = pd.Timestamp(value)
    except (TypeError, ValueError):
        return str(value)
    if pd.isna(ts):
        return None
    if ts.hour == 0 and ts.minute == 0 and ts.second == 0:
        return f"{ts.strftime('%b')} {ts.day}, {ts.year}"
    return f"{ts.strftime('%b')} {ts.day}, {ts.year} {ts.strftime('%H:%M')}"


def _human_span(start: Any, end: Any) -> str | None:
    try:
        a = pd.Timestamp(start)
        b = pd.Timestamp(end)
    except (TypeError, ValueError):
        return None
    if pd.isna(a) or pd.isna(b):
        return None
    if a == b:
        return _human_date(a)
    if a.year == b.year:
        return f"{a.strftime('%b')} {a.day} to {b.strftime('%b')} {b.day}, {a.year}"
    return f"{_human_date(a)} to {_human_date(b)}"


def _dedupe(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _signed_pct(value: Any) -> str:
    number = _to_float(value)
    if number is None:
        return "n/a"
    sign = "+" if number > 0 else ""
    return f"{sign}{number:.1f}%"


def _bulleted(lead: str, bullets: list[str]) -> str:
    """Join a short lead line with plain '- ' bullet lines."""
    head = lead.strip()
    if not head.endswith(":"):
        head = head.rstrip(" .!?") + ":"
    clean = [item.strip() for item in bullets if item and item.strip()]
    if not clean:
        return head.rstrip(":") + "."
    return head + "\n" + "\n".join(f"- {item}" for item in clean)


def _list_answer(
    lead: str,
    bullets: list[str],
    sources: list[str],
    grounded: bool = True,
    limit: int = 5,
) -> ProviderAnswer:
    clean = [item.strip() for item in bullets if item and item.strip()][:limit]
    return ProviderAnswer(_bulleted(lead, clean), sources, grounded)


# ---------------------------------------------------------------------------
# frame helpers


def _numeric_columns(frame: pd.DataFrame) -> list[str]:
    columns = []
    for column in frame.columns:
        series = frame[column]
        if pd.api.types.is_bool_dtype(series) or not pd.api.types.is_numeric_dtype(series):
            continue
        columns.append(str(column))
    return columns


def _categorical_columns(frame: pd.DataFrame) -> list[str]:
    columns = []
    for column in frame.columns:
        dtype = frame[column].dtype
        if (
            pd.api.types.is_numeric_dtype(dtype)
            or pd.api.types.is_bool_dtype(dtype)
            or pd.api.types.is_datetime64_any_dtype(dtype)
        ):
            continue
        columns.append(str(column))
    return columns


def _column_variants(column: str) -> set[str]:
    lower = str(column).lower()
    return {lower, lower.replace("_", " "), lower.replace("_", ""), lower.replace("-", " ")}


def _pluralize(label: str) -> str:
    text = (label or "").strip()
    if not text:
        return text
    if text.endswith("y") and len(text) > 1 and text[-2] not in "aeiou":
        return text[:-1] + "ies"
    if text.endswith(("s", "x", "z", "ch", "sh")):
        return text + "es"
    return text + "s"


def _match_columns(question_lower: str, columns: list[str], *, plural: bool = False) -> list[str]:
    """Return every column whose name (or underscore/space variant) appears as a word."""
    found: list[tuple[int, int, str]] = []
    for column in columns:
        variants: set[str] = set()
        for variant in _column_variants(column):
            if not variant:
                continue
            variants.add(variant)
            if plural:
                variants.update(_pluralize_word(variant))
        positions: list[int] = []
        for variant in variants:
            pattern = rf"(?<![a-z0-9]){re.escape(variant)}(?![a-z0-9])"
            match = re.search(pattern, question_lower)
            if match:
                positions.append(match.start())
        if positions:
            found.append((min(positions), -len(column), column))
    found.sort()
    return [column for _, _, column in found]


def _pluralize_word(word: str) -> set[str]:
    forms = {word}
    if word.endswith("y") and len(word) > 1 and word[-2] not in "aeiou":
        forms.add(word[:-1] + "ies")
    else:
        forms.add(word + "s")
        if word.endswith(("s", "x", "z", "ch", "sh")):
            forms.add(word + "es")
    return forms


def _known_words(columns: list[str]) -> set[str]:
    words: set[str] = set()
    for column in columns:
        lower = str(column).lower()
        words.add(lower)
        for variant in _column_variants(column):
            words.update(variant.split())
            for form in _pluralize_word(variant):
                words.update(form.split())
    return words


def _question_extra_tokens(
    question_lower: str,
    columns: list[str],
    *,
    extra_ignore: tuple[str, ...] = (),
) -> list[str]:
    known = _known_words(columns)
    ignore = set(_COMMON_QUESTION_WORDS) | known | {w.lower() for w in extra_ignore}
    extras: list[str] = []
    for token in re.findall(r"[a-z][a-z0-9_]*", question_lower):
        if len(token) < 2 or token in ignore:
            continue
        if token not in extras:
            extras.append(token)
    return extras


def _detect_op(question_lower: str) -> str | None:
    padded = f" {question_lower} "
    for op, words in _OP_WORDS:
        for word in words:
            if re.search(rf"(?<![a-z]){word}(?![a-z])", padded):
                return op
    return None


def _asks_count(question_lower: str, noun: str) -> bool:
    padded = f" {question_lower} "
    if f"{noun} count" in question_lower:
        return True
    if f"number of {noun}" in question_lower or f"how many {noun}" in question_lower:
        return True
    if f"total {noun}" in question_lower or f"count of {noun}" in question_lower:
        return True
    return f" {noun} " in padded and ("how many" in question_lower or "count" in question_lower)


def _asks_column_list(question_lower: str) -> bool:
    return any(
        phrase in question_lower
        for phrase in (
            "which columns",
            "what columns",
            "list columns",
            "column names",
            "list the columns",
            "what are the columns",
        )
    )


def _unknown_column_mention(question_lower: str, columns: list[str]) -> str | None:
    known: set[str] = set()
    for column in columns:
        known.update(_column_variants(column))
    for pattern in _UNKNOWN_COLUMN_PATTERNS:
        for raw in re.findall(pattern, question_lower):
            token = " ".join(str(raw).split()).strip(" '\"")
            if not token:
                continue
            words = token.split(" ")
            while words and words[-1] in _STOP_TOKENS:
                words.pop()
            while words and words[0] in _STOP_TOKENS:
                words.pop(0)
            if not words:
                continue
            candidate = " ".join(words)
            if candidate in known or candidate.replace(" ", "_") in known:
                continue
            if candidate in _STOP_TOKENS:
                continue
            return candidate
    return None


def _unknown_column_answer(token: str, columns: list[str]) -> ProviderAnswer:
    if not columns:
        return ProviderAnswer(
            f"I couldn't find a column called '{_readable(token)}' — "
            "this dataset has no columns yet.",
            ["Column profile"],
            False,
        )
    labels = {_readable(column).lower(): _readable(column) for column in columns}
    raw_names = {str(column).lower().replace("_", " "): column for column in columns}
    close_labels = difflib.get_close_matches(
        _readable(token).lower(), list(labels), n=3, cutoff=0.55
    )
    close_columns: list[str] = [labels[label] for label in close_labels]
    if not close_columns:
        close_raw = difflib.get_close_matches(
            str(token).lower().replace("_", " "), list(raw_names), n=3, cutoff=0.55
        )
        close_columns = [_readable(raw_names[name]) for name in close_raw]
    if close_columns:
        return ProviderAnswer(
            f"I couldn't find a column called '{_readable(token)}' in this dataset. "
            f"Did you mean: {', '.join(close_columns)}?",
            ["Column profile"],
            False,
        )
    listed = ", ".join(_readable(column) for column in columns[:8])
    more = ""
    if len(columns) > 8:
        more = f" and {len(columns) - 8:,} more"
    return ProviderAnswer(
        f"I couldn't find a column called '{_readable(token)}' in this dataset. "
        f"Available columns: {listed}{more}.",
        ["Column profile"],
        False,
    )


def _value_matches(
    question_lower: str, frame: pd.DataFrame, categorical_columns: list[str]
) -> list[tuple[str, str]]:
    """Categorical column values (not column names) appearing as whole words in the question."""
    candidates: list[tuple[int, int, int, str, str]] = []
    for column in categorical_columns:
        try:
            values = frame[column].dropna().unique()
        except Exception:
            continue
        for value in values:
            text = str(value).strip()
            if len(text) < 2 or text.lower() in _STOP_TOKENS:
                continue
            pattern = rf"(?<![a-z0-9]){re.escape(text.lower())}(?![a-z0-9])"
            match = re.search(pattern, question_lower)
            if match:
                candidates.append((match.start(), match.end(), len(text), column, text))
    candidates.sort(key=lambda item: (-item[2], item[0]))
    kept: list[tuple[int, int, int, str, str]] = []
    for item in candidates:
        start, end = item[0], item[1]
        if any(not (end <= other[0] or start >= other[1]) for other in kept):
            continue
        kept.append(item)
    kept.sort(key=lambda item: item[0])
    result: list[tuple[str, str]] = []
    seen: set[str] = set()
    for _start, _end, _length, column, text in kept:
        if text.lower() in seen:
            continue
        seen.add(text.lower())
        result.append((column, text))
    return result


def _agg_from_question(question_lower: str, column: str) -> str:
    if any(word in question_lower for word in ("average", "mean", "avg")):
        return "mean"
    if any(word in question_lower for word in ("total", "sum")):
        return "sum"
    return "mean" if _is_ratio(column) else "sum"


def _period_text(period: Any, monthly: bool) -> str:
    text = str(period)
    try:
        if monthly:
            ts = pd.Timestamp(text + "-01")
        else:
            ts = pd.Timestamp(text)
    except (TypeError, ValueError):
        return text
    if pd.isna(ts):
        return text
    if monthly:
        return f"{ts.strftime('%b')} {ts.year}"
    return f"{ts.strftime('%b')} {ts.day}, {ts.year}"


def _stats(context: AIContext) -> dict[str, Any]:
    raw = getattr(context.analysis, "summary_stats", None)
    return raw if isinstance(raw, dict) else {}


def _numeric_item(stats: dict[str, Any], frame: pd.DataFrame, column: str) -> dict[str, Any] | None:
    numeric = stats.get("numeric")
    if isinstance(numeric, dict) and isinstance(numeric.get(column), dict):
        item = numeric[column]
        if _to_float(item.get("count")) is not None and int(item["count"]) > 0:
            return item
    series = pd.to_numeric(frame[column], errors="coerce").dropna()
    count = int(len(series))
    if count == 0:
        return None
    return {
        "count": count,
        "mean": float(series.mean()),
        "median": float(series.median()),
        "min": float(series.min()),
        "max": float(series.max()),
        "sum": float(series.sum()),
    }


def _date_span(stats: dict[str, Any], frame: pd.DataFrame) -> str | None:
    datetimes = stats.get("datetime")
    if isinstance(datetimes, dict):
        for item in datetimes.values():
            if isinstance(item, dict) and item.get("min") and item.get("max"):
                span = _human_span(item["min"], item["max"])
                if span:
                    return span
    date_columns = [
        c for c in frame.columns if pd.api.types.is_datetime64_any_dtype(frame[c].dtype)
    ]
    for column in date_columns:
        series = frame[column].dropna()
        if not series.empty:
            span = _human_span(series.min(), series.max())
            if span:
                return span
    return None


def _primary_measure(stats: dict[str, Any], numeric_columns: list[str]) -> str:
    measure_cols = stats.get("numeric_columns")
    candidates = [str(c) for c in measure_cols] if isinstance(measure_cols, list) else []
    if not candidates:
        candidates = list(numeric_columns)
    if not candidates:
        return ""
    for hint in _MEASURE_HINTS:
        for column in candidates:
            if hint in column.lower():
                return column
    return candidates[0]


def _top_group(stats: dict[str, Any]) -> tuple[str, str, float | None, float | None] | None:
    group = stats.get("group_summary")
    if not isinstance(group, dict):
        return None
    groups = group.get("groups")
    if not isinstance(groups, list) or not groups or not isinstance(groups[0], dict):
        return None
    top = groups[0]
    name = top.get("group")
    if name is None:
        return None
    value = _to_float(top.get("value"))
    total = _to_float(group.get("total"))
    share = (
        round(value / total * 100.0, 2) if total not in (None, 0) and value is not None else None
    )
    return str(name), str(group.get("measure") or ""), value, share


_TREND_MARKERS = (
    "over time",
    "trend",
    "growth",
    "change over",
    "changed over",
    "by month",
    "monthly",
    "by day",
    "daily",
    "by quarter",
    "quarterly",
    "year over year",
    "grow over",
)
_COMPARE_MARKERS = (
    "compare",
    " vs ",
    " versus ",
    " vs. ",
    "difference between",
    "compared to",
)
_RANKING_WORDS = (
    "top",
    "best",
    "worst",
    "bottom",
    "leading",
    "highest",
    "lowest",
    "largest",
    "smallest",
    "most",
    "fewest",
    "least",
    "maximum",
    "minimum",
    "max",
    "min",
)


def _is_trend_question(question_lower: str) -> bool:
    if any(marker in question_lower for marker in _TREND_MARKERS):
        return True
    return bool(
        re.search(r"\bhow (?:did|has|does) .+ (?:change|grow|perform|move)", question_lower)
    )


def _is_compare_question(question_lower: str) -> bool:
    return any(marker in question_lower for marker in _COMPARE_MARKERS)


def _is_ranking_question(question_lower: str) -> bool:
    return any(re.search(rf"\b{re.escape(word)}\b", question_lower) for word in _RANKING_WORDS)


class StubAIProvider:
    """Data-backed briefing-style answers; never invents values."""

    name = "stub"

    def answer(self, question: str, context: AIContext) -> ProviderAnswer:
        text = (question or "").strip()
        if not text:
            return ProviderAnswer(_FALLBACK_TEXT, [], False)

        q = " ".join(text.lower().split())
        frame = context.frame
        all_columns = [str(c) for c in frame.columns]
        numeric_columns = _numeric_columns(frame)
        categorical_columns = _categorical_columns(frame)

        if q == _DEFAULT_QUESTION_LOWER or any(word in q for word in _OVERVIEW_WORDS):
            return self._overview(context, frame, numeric_columns, categorical_columns)

        if self._is_unsupported(q):
            return self._fallback()

        if "duplicate" in q or "data quality" in q:
            return self._quality(frame, all_columns, q)

        if _asks_count(q, "row") or _asks_count(q, "rows"):
            return ProviderAnswer(
                f"The dataset has {_rows(len(frame))}.", ["Dataset overview"], True
            )

        if _asks_count(q, "column") or _asks_count(q, "columns"):
            if not any(word in q for word in _MISSING_WORDS):
                return ProviderAnswer(
                    f"The dataset has {len(all_columns):,} columns.", ["Dataset overview"], True
                )

        unknown = _unknown_column_mention(q, all_columns)
        if unknown is not None:
            return _unknown_column_answer(unknown, all_columns)

        if any(word in q for word in _MISSING_WORDS):
            return self._missing(frame, all_columns, q)

        if _asks_column_list(q):
            listed = ", ".join(_readable(column) for column in all_columns)
            return ProviderAnswer(
                f"The dataset has {len(all_columns):,} columns: {listed}.",
                ["Column profile"],
                True,
            )

        numeric_matches = _match_columns(q, numeric_columns, plural=True)
        categorical_matches = _match_columns(q, categorical_columns, plural=True)
        value_matches = _value_matches(q, frame, categorical_columns)

        if "outlier" in q:
            return self._outliers(frame, numeric_columns, numeric_matches, q, all_columns)
        if "correlat" in q:
            return self._correlation(frame, numeric_columns, numeric_matches, q, all_columns)
        if _is_trend_question(q):
            return self._trend(frame, numeric_columns, numeric_matches, q, all_columns)
        if _is_compare_question(q):
            compared = self._compare(
                frame,
                numeric_columns,
                numeric_matches,
                value_matches,
                q,
                all_columns,
            )
            if compared is not None:
                return compared
        if _is_ranking_question(q):
            ranked = self._ranking(
                frame,
                numeric_columns,
                numeric_matches,
                categorical_matches,
                q,
                all_columns,
            )
            if ranked is not None:
                return ranked
        if value_matches:
            filtered = self._filter(
                frame, numeric_columns, numeric_matches, value_matches, q, all_columns
            )
            if filtered is not None:
                return filtered

        # Named numeric column: stats or unsupported grouped/ambiguous question.
        if numeric_matches:
            if len(numeric_matches) > 1 or any(word in q for word in _GROUP_WORDS):
                return self._fallback()
            column = numeric_matches[0]
            op = _detect_op(q)
            if op is not None:
                return self._numeric_stat(frame, column, op)
            return self._numeric_summary(frame, column)

        # Named categorical column: top values / distribution.
        if categorical_matches:
            if len(categorical_matches) > 1 or any(word in q for word in _GROUP_WORDS):
                return self._fallback()
            return self._categorical_top(frame, categorical_matches[0])

        return self._fallback()

    @staticmethod
    def _fallback() -> ProviderAnswer:
        return ProviderAnswer(_FALLBACK_TEXT, [], False)

    @staticmethod
    def _is_unsupported(question_lower: str) -> bool:
        if any(word in question_lower for word in _UNSUPPORTED_WORDS):
            return True
        if question_lower.startswith("why") or " why " in f" {question_lower} ":
            return True
        return False

    # -- data quality -----------------------------------------------------

    def _quality(self, frame: pd.DataFrame, all_columns: list[str], q: str) -> ProviderAnswer:
        rows = int(len(frame))
        cols = len(all_columns)
        dups = int(frame.duplicated().sum()) if rows else 0
        missing = int(frame.isna().sum().sum()) if rows and cols else 0
        cell_total = rows * cols
        pct = (missing / cell_total * 100.0) if cell_total else 0.0
        if "data quality" not in q:
            if rows == 0:
                text = "This dataset is empty — there are no rows to check for duplicates."
            elif dups == 0:
                text = f"The cleaned dataset has no duplicate rows across {rows:,} rows."
            else:
                text = f"The cleaned dataset has {dups:,} duplicate rows across {rows:,} rows."
            return ProviderAnswer(text, ["Column profile"], True)
        if rows == 0:
            return ProviderAnswer(
                "This dataset is empty — there are 0 rows and no data quality issues to report.",
                ["Column profile"],
                True,
            )
        lead = f"Data quality summary ({rows:,} rows, {cols:,} columns):"
        bullets: list[str] = []
        if missing == 0:
            bullets.append("Missing values: no missing cells")
        else:
            counts = [(column, int(frame[column].isna().sum())) for column in all_columns]
            flagged = sorted(
                [(column, count) for column, count in counts if count > 0],
                key=lambda item: -item[1],
            )
            top_parts = [f"{_readable(column)} ({count:,})" for column, count in flagged[:3]]
            bullets.append(f"Missing cells: {missing:,} ({_pct(pct)} of cells)")
            bullets.append(
                f"Columns with missing values: {len(flagged)} (mostly {', '.join(top_parts)})"
            )
        if dups == 0:
            bullets.append("Duplicate rows: no duplicate rows")
        else:
            bullets.append(f"Duplicate rows: {dups:,} duplicate rows")
        bullets.append(f"Total cells: {cell_total:,}")
        return _list_answer(lead, bullets, ["Column profile"], True)

    # -- outliers ---------------------------------------------------------

    def _outliers(
        self,
        frame: pd.DataFrame,
        numeric_columns: list[str],
        numeric_matches: list[str],
        q: str,
        all_columns: list[str],
    ) -> ProviderAnswer:
        if len(numeric_matches) > 1:
            return self._fallback()
        column = numeric_matches[0] if numeric_matches else ""
        if not column:
            extras = _question_extra_tokens(q, all_columns + numeric_columns)
            if extras:
                return _unknown_column_answer(extras[0], all_columns)
            if not numeric_columns:
                return ProviderAnswer(
                    "This dataset has no numeric columns to check for outliers.",
                    ["Column profile"],
                    False,
                )
            column = _primary_measure({}, numeric_columns)
        series = pd.to_numeric(frame[column], errors="coerce").dropna()
        count_values = int(len(series))
        label = _readable(column)
        sources = [f"{label} summary"]
        if count_values == 0:
            return ProviderAnswer(
                f"{label} has no numeric values to check for outliers.", sources, False
            )
        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = q3 - q1
        if iqr > 0:
            outlier_count = int(((series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)).sum())
        else:
            outlier_count = 0
        pct = outlier_count / count_values * 100.0 if count_values else 0.0
        low_v = _fmt(series.min(), column)
        high_v = _fmt(series.max(), column)
        lead = f"{label} outliers (1.5x IQR):"
        if outlier_count > 0:
            noun = "value" if outlier_count == 1 else "values"
            outlier_line = f"Outliers: {outlier_count:,} outlier {noun} ({_pct(pct)} of rows)"
        else:
            outlier_line = "Outliers: none (0 outlier values beyond 1.5x IQR)"
        bullets = [
            outlier_line,
            f"Range: {low_v} to {high_v}",
            f"Quartiles: Q1 {_fmt(q1, column)}, Q3 {_fmt(q3, column)}, IQR {_fmt(iqr, column)}",
            f"Values checked: {count_values:,}",
        ]
        return _list_answer(lead, bullets, sources, True)

    # -- correlation ------------------------------------------------------

    def _correlation(
        self,
        frame: pd.DataFrame,
        numeric_columns: list[str],
        numeric_matches: list[str],
        q: str,
        all_columns: list[str],
    ) -> ProviderAnswer:
        extras = _question_extra_tokens(q, all_columns + numeric_columns)
        if extras and len(numeric_matches) <= 1:
            return _unknown_column_answer(extras[0], all_columns)
        if len(numeric_matches) > 2:
            extras = _question_extra_tokens(q, all_columns + numeric_columns)
            if extras:
                return _unknown_column_answer(extras[0], all_columns)

        def pair_stat(a: str, b: str) -> tuple[float, int] | None:
            x = pd.to_numeric(frame[a], errors="coerce")
            y = pd.to_numeric(frame[b], errors="coerce")
            mask = x.notna() & y.notna()
            count = int(mask.sum())
            if count < 3:
                return None
            xv, yv = x[mask], y[mask]
            if xv.nunique() < 2 or yv.nunique() < 2:
                return None
            r = _to_float(xv.corr(yv))
            return (r, count) if r is not None else None

        candidates: list[tuple[str, str, float, int]] = []
        if len(numeric_matches) == 2:
            result = pair_stat(numeric_matches[0], numeric_matches[1])
            if result is not None:
                candidates.append((numeric_matches[0], numeric_matches[1], result[0], result[1]))
        elif len(numeric_matches) == 1:
            base = numeric_matches[0]
            for other in numeric_columns:
                if other == base:
                    continue
                result = pair_stat(base, other)
                if result is not None:
                    candidates.append((base, other, result[0], result[1]))
        else:
            for index in range(len(numeric_columns)):
                for other_index in range(index + 1, len(numeric_columns)):
                    a, b = numeric_columns[index], numeric_columns[other_index]
                    result = pair_stat(a, b)
                    if result is not None:
                        candidates.append((a, b, result[0], result[1]))
        if not candidates:
            return ProviderAnswer(
                "I can't compute a correlation: this dataset needs at least two numeric "
                "columns with enough paired values and variation.",
                ["Correlations"],
                False,
            )
        ranked = sorted(candidates, key=lambda item: abs(item[2]), reverse=True)
        if len(ranked) == 1:
            a, b, r, count = ranked[0]
            magnitude = abs(r)
            strength = (
                "strong" if magnitude >= 0.7 else ("moderate" if magnitude >= 0.4 else "weak")
            )
            direction = "positive" if r > 0 else "negative"
            bullets = [
                f"Pair: {_readable(a)} and {_lower_label(b)}",
                f"Relationship: {strength} {direction} correlation (r = {r:.2f})",
                f"Sample size: n = {count:,} rows",
            ]
            return _list_answer("Correlation summary:", bullets, ["Correlations"], True)

        def corr_line(pair: tuple[str, str, float, int]) -> str:
            col_a, col_b, value, n = pair
            magnitude = abs(value)
            strength = (
                "strong" if magnitude >= 0.7 else ("moderate" if magnitude >= 0.4 else "weak")
            )
            direction = "positive" if value > 0 else "negative"
            return (
                f"{_readable(col_a)} and {_lower_label(col_b)}: r = {value:.2f} "
                f"({strength} {direction}, n = {n:,})"
            )

        shown = ranked[:5]
        if len(numeric_matches) == 1:
            base = numeric_matches[0]
            bullets = []
            for pair in shown:
                col_a, col_b, value, n = pair
                other = col_b if col_a == base else col_a
                magnitude = abs(value)
                strength = (
                    "strong" if magnitude >= 0.7 else ("moderate" if magnitude >= 0.4 else "weak")
                )
                direction = "positive" if value > 0 else "negative"
                bullets.append(
                    f"{_readable(other)}: r = {value:.2f} ({strength} {direction}, n = {n:,})"
                )
            return _list_answer(
                f"Correlations with {_lower_label(base)} (strongest first):",
                bullets,
                ["Correlations"],
                True,
            )
        return _list_answer(
            "Strongest correlations (absolute r, highest first):",
            [corr_line(pair) for pair in shown],
            ["Correlations"],
            True,
        )

    # -- time trend -------------------------------------------------------

    def _trend(
        self,
        frame: pd.DataFrame,
        numeric_columns: list[str],
        numeric_matches: list[str],
        q: str,
        all_columns: list[str],
    ) -> ProviderAnswer:
        if len(numeric_matches) > 1:
            return self._fallback()
        metric = numeric_matches[0] if numeric_matches else ""
        if not metric:
            extras = _question_extra_tokens(q, all_columns + numeric_columns)
            if extras:
                return _unknown_column_answer(extras[0], all_columns)
            if not numeric_columns:
                return ProviderAnswer(
                    "This dataset has no numeric column to track over time.",
                    ["Dataset overview"],
                    False,
                )
            metric = _primary_measure({}, numeric_columns)
        date_columns = [
            c for c in frame.columns if pd.api.types.is_datetime64_any_dtype(frame[c].dtype)
        ]
        if not date_columns:
            return ProviderAnswer(
                "I can't compute a trend because this dataset has no date column.",
                ["Dataset overview"],
                False,
            )
        mentioned_dates = _match_columns(q, date_columns, plural=True)
        date_col = mentioned_dates[0] if mentioned_dates else date_columns[0]
        values = pd.to_numeric(frame[metric], errors="coerce")
        work = pd.DataFrame({"date": frame[date_col], "value": values}).dropna()
        label = _readable(metric)
        sources = [f"{label} trend"]
        if work.empty or work["date"].nunique() < 2:
            return ProviderAnswer(
                f"There aren't enough dated records to show a trend for {_lower_label(metric)}.",
                sources,
                True,
            )
        distinct_dates = int(work["date"].nunique())
        if "month" in q:
            monthly = True
        elif any(word in q for word in ("daily", "by day", "per day")):
            monthly = False
        else:
            monthly = distinct_dates > 60
        periods = work["date"].dt.strftime("%Y-%m" if monthly else "%Y-%m-%d")
        agg = _agg_from_question(q, metric)
        grouped = work.groupby(periods)["value"].agg(agg).sort_index()
        if len(grouped) < 2:
            return ProviderAnswer(
                f"There aren't enough time periods to show a trend for {_lower_label(metric)}.",
                sources,
                True,
            )
        first_period, last_period = grouped.index[0], grouped.index[-1]
        first_value, last_value = float(grouped.iloc[0]), float(grouped.iloc[-1])
        first_label = _period_text(first_period, monthly)
        last_label = _period_text(last_period, monthly)
        period_word = "Monthly" if monthly else "Daily"
        agg_word = "average " if agg == "mean" else ""
        measure = _lower_label(metric)
        change = last_value - first_value
        pct = (change / abs(first_value) * 100.0) if first_value != 0 else None
        lead = f"{period_word} {agg_word}{measure} trend from {first_label} to {last_label}:"
        bullets = [
            f"Start ({first_label}): {_fmt(first_value, metric)}",
            f"End ({last_label}): {_fmt(last_value, metric)}",
        ]
        if abs(change) < 1e-9:
            bullets.append("Change: flat over the period (0)")
        else:
            sign = "+" if change > 0 else "-"
            change_text = f"{sign}{_fmt(abs(change), metric)}"
            if pct is not None:
                change_text += f" ({_signed_pct(pct)})"
            bullets.append(f"Change: {change_text}")
        high_idx = int(grouped.to_numpy().argmax())
        low_idx = int(grouped.to_numpy().argmin())
        high_period, low_period = grouped.index[high_idx], grouped.index[low_idx]
        high_value, low_value = float(grouped.iloc[high_idx]), float(grouped.iloc[low_idx])
        if abs(change) >= 1e-9:
            bullets.append(
                f"Peak: {_fmt(high_value, metric)} in {_period_text(high_period, monthly)}"
            )
            bullets.append(f"Low: {_fmt(low_value, metric)} in {_period_text(low_period, monthly)}")
        return _list_answer(lead, bullets, sources, True)

    # -- comparison -------------------------------------------------------

    def _compare(
        self,
        frame: pd.DataFrame,
        numeric_columns: list[str],
        numeric_matches: list[str],
        value_matches: list[tuple[str, str]],
        q: str,
        all_columns: list[str],
    ) -> ProviderAnswer | None:
        if len(numeric_matches) > 1:
            return self._compare_columns(frame, numeric_matches[0], numeric_matches[1], q)
        entities = value_matches[:2]
        if len(entities) < 2:
            return None
        metric = numeric_matches[0] if numeric_matches else ""
        if not metric:
            extra_ignore = tuple(word for _, value in entities for word in value.lower().split())
            extras = _question_extra_tokens(
                q, all_columns + numeric_columns, extra_ignore=extra_ignore
            )
            if extras:
                return _unknown_column_answer(extras[0], all_columns)
        return self._compare_groups(frame, entities, metric, q)

    def _compare_groups(
        self,
        frame: pd.DataFrame,
        entities: list[tuple[str, str]],
        metric: str,
        q: str,
    ) -> ProviderAnswer:
        (col_a, val_a), (col_b, val_b) = entities
        if metric:
            agg = _agg_from_question(q, metric)
            results: list[tuple[str, float | None]] = []
            for column, value in entities:
                mask = frame[column].astype(str).str.strip().str.lower() == value.strip().lower()
                series = pd.to_numeric(frame.loc[mask, metric], errors="coerce").dropna()
                if series.empty:
                    results.append((value, None))
                elif agg == "mean":
                    results.append((value, float(series.mean())))
                else:
                    results.append((value, float(series.sum())))
            (name_a, value_a), (name_b, value_b) = results
            label = _lower_label(metric)
            if value_a is None or value_b is None:
                missing = name_a if value_a is None else name_b
                return ProviderAnswer(
                    f"{missing} has no numeric {label} values to compare.",
                    [f"{_readable(metric)} comparison"],
                    True,
                )
            fmt_a = _fmt(value_a, metric)
            fmt_b = _fmt(value_b, metric)
            agg_word = "average" if agg == "mean" else "total"
            bullets = [f"{name_a}: {fmt_a}", f"{name_b}: {fmt_b}"]
            if abs(value_a - value_b) < 1e-9:
                bullets.append("Gap: 0 (equal)")
            else:
                if value_a > value_b:
                    winner, winner_value, loser_value = name_a, value_a, value_b
                else:
                    winner, winner_value, loser_value = name_b, value_b, value_a
                diff = abs(winner_value - loser_value)
                if loser_value > 0:
                    bullets.append(
                        f"Gap: {winner} higher by {_fmt(diff, metric)} "
                        f"({winner_value / loser_value:.2f}x)"
                    )
                else:
                    bullets.append(f"Gap: {winner} higher by {_fmt(diff, metric)}")
            return _list_answer(
                f"{_readable(metric)} comparison ({agg_word}):",
                bullets,
                [f"{_readable(metric)} comparison"],
                True,
            )

        counts = []
        for column, value in entities:
            mask = frame[column].astype(str).str.strip().str.lower() == value.strip().lower()
            counts.append((value, int(mask.sum())))
        (name_a, count_a), (name_b, count_b) = counts
        bullets = [f"{name_a}: {count_a:,} records", f"{name_b}: {count_b:,} records"]
        if count_a == count_b:
            bullets.append("Gap: 0 (equal)")
        else:
            winner, high, low = (
                (name_a, count_a, count_b) if count_a > count_b else (name_b, count_b, count_a)
            )
            bullets.append(f"Gap: {winner} has {high - low:,} more")
        return _list_answer("Record count comparison:", bullets, ["Record counts"], True)

    def _compare_columns(
        self, frame: pd.DataFrame, column_a: str, column_b: str, q: str
    ) -> ProviderAnswer:
        def aggregate(column: str) -> tuple[float | None, str]:
            series = pd.to_numeric(frame[column], errors="coerce").dropna()
            if series.empty:
                return None, "total"
            agg = _agg_from_question(q, column)
            word = "total" if agg == "sum" else "average"
            value = float(series.sum()) if agg == "sum" else float(series.mean())
            return value, word

        value_a, word_a = aggregate(column_a)
        value_b, word_b = aggregate(column_b)
        label_a, label_b = _lower_label(column_a), _lower_label(column_b)
        if value_a is None or value_b is None:
            return ProviderAnswer(
                "One of those columns has no numeric values to compare.",
                [f"{_readable(column_a)} comparison"],
                False,
            )
        fmt_a = _fmt(value_a, column_a)
        fmt_b = _fmt(value_b, column_b)
        bullets = [
            f"{_readable(column_a)} ({word_a}): {fmt_a}",
            f"{_readable(column_b)} ({word_b}): {fmt_b}",
        ]
        if abs(value_a - value_b) < 1e-9:
            bullets.append("Gap: 0 (equal)")
        elif value_a > value_b:
            relation = (
                f"{label_a} is {value_a / value_b:.2f}x higher"
                if value_b > 0
                else f"{label_a} is higher"
            )
            bullets.append(f"Gap: {relation}")
        else:
            relation = (
                f"{label_b} is {value_b / value_a:.2f}x higher"
                if value_a > 0
                else f"{label_b} is higher"
            )
            bullets.append(f"Gap: {relation}")
        return _list_answer(
            "Column comparison:",
            bullets,
            [f"{_readable(column_a)} vs {_readable(column_b)}"],
            True,
        )

    # -- ranking ----------------------------------------------------------

    def _ranking(
        self,
        frame: pd.DataFrame,
        numeric_columns: list[str],
        numeric_matches: list[str],
        categorical_matches: list[str],
        q: str,
        all_columns: list[str],
    ) -> ProviderAnswer | None:
        if not categorical_matches:
            return None
        if len(numeric_matches) > 1:
            return self._fallback()
        category_col = categorical_matches[0]
        metric = numeric_matches[0] if numeric_matches else ""
        count_match = re.search(r"\b(?:top|best|bottom|worst|first|last)\s+(\d{1,2})\b", q)
        requested = int(count_match.group(1)) if count_match else None
        if requested is not None:
            requested = max(1, min(10, requested))
        ascending = any(
            re.search(rf"\b{re.escape(word)}\b", q)
            for word in ("worst", "bottom", "lowest", "smallest", "fewest", "least")
        )
        if not metric:
            by_match = re.search(
                r"\b(?:by|in terms of|for)\s+(?:the\s+)?"
                r"([a-z][a-z0-9_]*(?:\s+[a-z][a-z0-9_]*){0,2})",
                q,
            )
            phrase = ""
            if by_match:
                words = by_match.group(1).split(" ")
                while words and words[-1] in _COMMON_QUESTION_WORDS:
                    words.pop()
                while words and words[0] in _COMMON_QUESTION_WORDS:
                    words.pop(0)
                phrase = " ".join(words)
            known = _known_words(all_columns + numeric_columns)
            count_signals = bool(requested) or any(
                token in q for token in ("row", "record", "count", "most", "fewest", "least")
            )
            if phrase and phrase not in known and phrase.replace(" ", "_") not in known:
                if phrase in {"rows", "records", "record", "count", "number"}:
                    count_signals = True
                else:
                    return _unknown_column_answer(phrase, all_columns)
            if not count_signals and not phrase:
                return None
            metric = ""
        if requested is None:
            if any(word in q for word in ("top", "bottom")):
                requested = 3
            else:
                requested = 1

        cat_series = frame[category_col].dropna().map(str)
        agg = "count"
        if metric:
            values = pd.to_numeric(frame[metric], errors="coerce")
            work = pd.DataFrame({"group": cat_series, "value": values}).dropna()
            if work.empty:
                return ProviderAnswer(
                    f"There are no paired values for {_lower_label(metric)} by "
                    f"{_lower_label(category_col)}.",
                    [f"{_readable(metric)} by {_readable(category_col)}"],
                    True,
                )
            agg = _agg_from_question(q, metric)
            grouped = work.groupby("group")["value"].agg(agg).sort_values(ascending=ascending)
        else:
            if cat_series.empty:
                return ProviderAnswer(
                    f"There are no {_lower_label(category_col)} values to rank.",
                    ["Dataset overview"],
                    True,
                )
            grouped = cat_series.value_counts().sort_values(ascending=ascending)
        total_groups = int(len(grouped))
        if total_groups == 0:
            return ProviderAnswer(
                f"There are no {_lower_label(category_col)} values to rank.",
                ["Dataset overview"],
                True,
            )
        wanted = min(requested, total_groups)
        shown = min(wanted, 5)
        items = [(str(group), float(value)) for group, value in grouped.head(shown).items()]
        if shown == 1:
            group, value = items[0]
            if agg == "count":
                word = "fewest" if ascending else "most"
                text = (
                    f"{group} is the {_lower_label(category_col)} with the {word} records "
                    f"({int(round(value)):,})."
                )
                source = f"Record count by {_readable(category_col)}"
            else:
                agg_word = "average" if agg == "mean" else "total"
                word = "lowest" if ascending else "highest"
                text = (
                    f"{group} has the {word} {agg_word} {_lower_label(metric)} "
                    f"at {_fmt(value, metric)}."
                )
                source = f"{_readable(metric)} by {_readable(category_col)}"
            return ProviderAnswer(text, [source], True)
        cat_plural = _pluralize(_lower_label(category_col))
        lead_word = "Bottom" if ascending else "Top"
        total_all = float(grouped.sum())
        bullets: list[str] = []
        if agg == "count":
            source = f"Record count by {_readable(category_col)}"
            lead = f"{lead_word} {shown} of {total_groups} {cat_plural} by record count:"
            for group, value in items:
                count = int(round(value))
                noun = "record" if count == 1 else "records"
                line = f"{group}: {count:,} {noun}"
                if total_all:
                    line += f" ({_pct(value / total_all * 100.0)})"
                bullets.append(line)
        else:
            agg_word = "average" if agg == "mean" else "total"
            source = f"{_readable(metric)} by {_readable(category_col)}"
            lead = (
                f"{lead_word} {shown} of {total_groups} {cat_plural} by {agg_word} "
                f"{_lower_label(metric)}:"
            )
            for group, value in items:
                line = f"{group}: {_fmt(value, metric)}"
                if agg == "sum" and total_all:
                    line += f" ({_pct(value / total_all * 100.0)})"
                bullets.append(line)
        return _list_answer(lead, bullets, [source], True)

    # -- filtered group metric -------------------------------------------

    def _filter(
        self,
        frame: pd.DataFrame,
        numeric_columns: list[str],
        numeric_matches: list[str],
        value_matches: list[tuple[str, str]],
        q: str,
        all_columns: list[str],
    ) -> ProviderAnswer | None:
        if len(numeric_matches) > 1:
            return None
        if not numeric_matches:
            extra_ignore = tuple(
                word for _, value in value_matches for word in value.lower().split()
            )
            extras = _question_extra_tokens(
                q, all_columns + numeric_columns, extra_ignore=extra_ignore
            )
            if extras:
                return _unknown_column_answer(extras[0], all_columns)
            return None
        metric = numeric_matches[0]
        masks: dict[str, pd.Series] = {}
        for column, value in value_matches:
            mask = frame[column].astype(str).str.strip().str.lower() == value.strip().lower()
            masks[column] = masks[column] | mask if column in masks else mask
        combined: pd.Series | None = None
        for mask in masks.values():
            combined = mask if combined is None else combined & mask
        if combined is None:
            return None
        subset = frame[combined]
        series = pd.to_numeric(subset[metric], errors="coerce").dropna()
        values_label = " / ".join(value for _, value in value_matches)
        source = f"{_readable(metric)} for {values_label}"
        if series.empty:
            return ProviderAnswer(
                f"There are no {_lower_label(metric)} values for {values_label}.",
                [source],
                True,
            )
        agg = _agg_from_question(q, metric)
        agg_word = "total" if agg == "sum" else "average"
        value = float(series.sum()) if agg == "sum" else float(series.mean())
        other = float(series.mean()) if agg == "sum" else float(series.sum())
        word = "Total" if agg == "sum" else "Average"
        other_label = "Average per row" if agg == "sum" else "Total"
        bullets = [
            f"{word} {_lower_label(metric)}: {_fmt(value, metric)}",
            f"Records: {len(series):,} rows",
            f"{other_label}: {_fmt(other, metric)}",
        ]
        return _list_answer(
            f"{_readable(metric)} for {values_label} ({agg_word}):",
            bullets,
            [source],
            True,
        )

    # -- overview ---------------------------------------------------------

    def _overview(
        self,
        context: AIContext,
        frame: pd.DataFrame,
        numeric_columns: list[str],
        categorical_columns: list[str],
    ) -> ProviderAnswer:
        rows = int(len(frame))
        cols = int(len(frame.columns))
        if rows == 0:
            return ProviderAnswer(
                "This dataset is empty — there are 0 rows, so there's nothing to analyze yet.",
                ["Dataset overview"],
                True,
            )

        stats = _stats(context)
        sources: list[str] = ["Dataset overview"]
        bullets: list[str] = []

        span = _date_span(stats, frame)
        if rows < 5:
            lead = f"This is a small dataset ({_rows(rows)} across {cols:,} columns):"
        elif span:
            lead = f"Here is the current picture ({rows:,} rows, {span}):"
        else:
            lead = f"Here is the current picture ({rows:,} rows across {cols:,} columns):"

        primary = _primary_measure(stats, numeric_columns)
        primary_item: dict[str, Any] | None = None
        if primary:
            primary_item = _numeric_item(stats, frame, primary)
            if primary_item is not None:
                count = int(primary_item.get("count", 0))
                label = _lower_label(primary)
                if _is_ratio(primary):
                    if count == 1:
                        bullets.append(
                            f"{_readable(primary)}: {_fmt(primary_item.get('mean'), primary)}"
                        )
                    else:
                        bullets.append(
                            f"Average {label}: {_fmt(primary_item.get('mean'), primary)}"
                        )
                elif count == 1:
                    bullets.append(
                        f"{_readable(primary)}: {_fmt(primary_item.get('sum'), primary)}"
                    )
                else:
                    bullets.append(f"Total {label}: {_fmt(primary_item.get('sum'), primary)}")
                    bullets.append(f"Average per row: {_fmt(primary_item.get('mean'), primary)}")
                sources.append(f"{_readable(primary)} summary")

        group = _top_group(stats)
        if group is not None:
            name, measure, value, share = group
            category = str((stats.get("group_summary") or {}).get("category") or "group")
            measure_name = _lower_label(measure or primary)
            if share is not None:
                bullets.append(
                    f"Top {_lower_label(category)}: {name} ({_pct(share)} of total {measure_name})"
                )
            else:
                bullets.append(
                    f"Top {_lower_label(category)}: {name} ({_fmt(value, measure or primary)})"
                )
            sources.append(f"{_readable(category)} distribution")
        else:
            categorical = stats.get("categorical")
            cat_order_list: list[str] = []
            categorical_cols = stats.get("categorical_columns")
            if isinstance(categorical_cols, list):
                cat_order_list = [str(c) for c in categorical_cols]
            if isinstance(categorical, dict):
                for col in categorical:
                    if str(col) not in cat_order_list:
                        cat_order_list.append(str(col))
            for col in categorical_columns:
                if col not in cat_order_list:
                    cat_order_list.append(col)
            added = 0
            for category_column in cat_order_list:
                cat_item = (
                    categorical.get(category_column) if isinstance(categorical, dict) else None
                )
                if isinstance(cat_item, dict) and cat_item.get("top") is not None:
                    top_count = int(_to_float(cat_item.get("top_count")) or 0)
                    bullets.append(
                        f"Top {_lower_label(category_column)}: {cat_item.get('top')} "
                        f"({top_count:,} rows, {_pct(cat_item.get('top_pct'))})"
                    )
                    sources.append(f"{_readable(category_column)} distribution")
                    added += 1
                elif category_column in frame.columns:
                    series = frame[category_column].dropna()
                    if not series.empty:
                        counts = series.value_counts()
                        top_value = counts.index[0]
                        top_count = int(counts.iloc[0])
                        share = top_count / len(series) * 100.0 if len(series) else 0.0
                        bullets.append(
                            f"Top {_lower_label(category_column)}: {top_value} "
                            f"({top_count:,} rows, {_pct(share)})"
                        )
                        sources.append(f"{_readable(category_column)} distribution")
                        added += 1
                if added >= 3 or len(bullets) >= 3:
                    break

        trend = stats.get("trend")
        if isinstance(trend, dict) and trend:
            change = _to_float(trend.get("change_pct"))
            if change is not None:
                bullets.append(f"Growth first half → second half: {_signed_pct(change)}")
            else:
                bullets.append(
                    f"Trend first half → second half: {_fmt(trend.get('first_half_avg'))} → "
                    f"{_fmt(trend.get('second_half_avg'))}"
                )
            sources.append("Trend")
        else:
            correlations = stats.get("correlations")
            if (
                isinstance(correlations, list)
                and correlations
                and isinstance(correlations[0], dict)
            ):
                top_pair = correlations[0]
                r = _to_float(top_pair.get("r"))
                if r is not None:
                    strength = (
                        "strong" if abs(r) >= 0.7 else ("moderate" if abs(r) >= 0.4 else "weak")
                    )
                    direction = "positive" if r > 0 else "negative"
                    bullets.append(
                        f"Strongest correlation: {_readable(top_pair.get('x'))} and "
                        f"{_lower_label(top_pair.get('y'))} "
                        f"(r = {r:.2f}, {strength} {direction})"
                    )
                    sources.append("Correlations")
            outlier = self._biggest_outlier(stats, primary)
            if outlier is not None and len(bullets) < 5:
                column, count, pct = outlier
                bullets.append(
                    f"Outliers ({_readable(column)}): {count:,} "
                    f"{'value' if count == 1 else 'values'} ({_pct(pct)} of rows)"
                )
                sources.append("Outliers")

        if len(bullets) < 3 and primary_item is not None:
            bullets.append(
                f"Range ({_lower_label(primary)}): {_fmt(primary_item.get('min'), primary)} to "
                f"{_fmt(primary_item.get('max'), primary)}"
            )
        for extra in (
            f"Columns: {cols:,}",
            f"Numeric columns: {len(numeric_columns):,}",
            f"Categorical columns: {len(categorical_columns):,}",
        ):
            if len(bullets) >= 3:
                break
            bullets.append(extra)

        return _list_answer(lead, bullets, _dedupe(sources)[:4], True)

    @staticmethod
    def _trend_sentence(trend: dict[str, Any]) -> str:
        measure = _lower_label(trend.get("measure") or "the measure")
        change = _to_float(trend.get("change_pct"))
        if change is None:
            return (
                f"{measure.capitalize()} moved from {_fmt(trend.get('first_half_avg'))} in the "
                f"first half to {_fmt(trend.get('second_half_avg'))} in the second half."
            )
        if change == 0:
            return f"{measure.capitalize()} was flat between the first half and the second half."
        verb = "grew" if change > 0 else "fell"
        return (
            f"{measure.capitalize()} {verb} {_pct(abs(change))} from the first half "
            "to the second half."
        )

    @staticmethod
    def _biggest_outlier(stats: dict[str, Any], primary: str = "") -> tuple[str, int, float] | None:
        numeric = stats.get("numeric")
        if not isinstance(numeric, dict) or not numeric:
            return None
        order = [primary] if primary in numeric else []
        order += [col for col in numeric if col not in order]
        for column in order:
            item = numeric.get(column)
            if not isinstance(item, dict):
                continue
            count = int(_to_float(item.get("outliers")) or 0)
            if count > 0:
                pct = _to_float(item.get("outlier_pct")) or 0.0
                return str(column), count, pct
        return None

    # -- direct numeric questions ----------------------------------------

    def _numeric_stat(self, frame: pd.DataFrame, column: str, op: str) -> ProviderAnswer:
        series = pd.to_numeric(frame[column], errors="coerce").dropna()
        count = int(len(series))
        label = _readable(column)
        sources = [f"{label} summary"]
        if count == 0:
            return ProviderAnswer(
                f"{label} has no numeric values, so I can't compute its {_OP_LABELS[op]}.",
                sources,
                False,
            )
        low = _lower_label(column)
        mean_v, min_v, max_v = series.mean(), series.min(), series.max()
        if op == "mean":
            if count == 1:
                text = f"The only {low} value is {_fmt(mean_v, column)}."
            else:
                text = (
                    f"{label} averages {_fmt(mean_v, column)} across {count:,} rows, ranging from "
                    f"{_fmt(min_v, column)} to {_fmt(max_v, column)}."
                )
        elif op == "median":
            text = (
                f"The median {low} is {_fmt(series.median(), column)} across {count:,} rows, "
                f"ranging from {_fmt(min_v, column)} to {_fmt(max_v, column)}."
            )
            if count == 1:
                text = f"The only {low} value is {_fmt(series.median(), column)}."
        elif op == "sum":
            total_v = series.sum()
            if count == 1:
                text = f"The total for {label} is {_fmt(total_v, column)} in the single row."
            elif _is_money(column):
                text = (
                    f"Total {low} is {_fmt(total_v, column)} across {count:,} rows, averaging "
                    f"{_fmt(mean_v, column)} per row."
                )
            else:
                text = f"The total for {label} is {_fmt(total_v, column)} across {count:,} rows."
        elif op == "max":
            text = f"{label} reaches a high of {_fmt(max_v, column)} across {count:,} rows."
            if count == 1:
                text = f"The only {low} value is {_fmt(max_v, column)}."
        elif op == "min":
            text = f"{label} reaches a low of {_fmt(min_v, column)} across {count:,} rows."
            if count == 1:
                text = f"The only {low} value is {_fmt(min_v, column)}."
        else:
            return self._fallback()
        return ProviderAnswer(text, sources, True)

    def _numeric_summary(self, frame: pd.DataFrame, column: str) -> ProviderAnswer:
        series = pd.to_numeric(frame[column], errors="coerce").dropna()
        count = int(len(series))
        label = _readable(column)
        sources = [f"{label} summary"]
        if count == 0:
            return ProviderAnswer(f"{label} has no numeric values to summarize.", sources, False)
        low = _lower_label(column)
        mean_v, min_v, max_v = series.mean(), series.min(), series.max()
        if count == 1:
            return ProviderAnswer(f"The only {low} value is {_fmt(mean_v, column)}.", sources, True)
        if _is_ratio(column):
            text = (
                f"{label} averages {_fmt(mean_v, column)} across {count:,} rows, ranging from "
                f"{_fmt(min_v, column)} to {_fmt(max_v, column)}."
            )
        else:
            text = (
                f"Total {low} is {_fmt(series.sum(), column)} across {count:,} rows, averaging "
                f"{_fmt(mean_v, column)} per row and ranging from {_fmt(min_v, column)} to "
                f"{_fmt(max_v, column)}."
            )
        return ProviderAnswer(text, sources, True)

    # -- direct categorical questions ------------------------------------

    def _categorical_top(self, frame: pd.DataFrame, column: str) -> ProviderAnswer:
        series = frame[column].dropna()
        total = int(len(series))
        distinct = int(series.nunique())
        label = _readable(column)
        low = _lower_label(column)
        sources = [f"{label} distribution"]
        if total == 0:
            return ProviderAnswer(f"{label} has no values to summarize.", sources, True)
        counts = series.value_counts()
        top_value = counts.index[0]
        top_count = int(counts.iloc[0])
        if distinct == 1:
            return ProviderAnswer(
                f"All {total:,} rows have the same {low}: {top_value}.",
                sources,
                True,
            )
        share = top_count / total * 100.0
        text = f"{top_value} is the most common {low} with {_rows(top_count)} ({_pct(share)})"
        rest = list(counts.items())[1:3]
        if rest:
            followers = [f"{value} ({int(count):,})" for value, count in rest]
            if len(followers) == 1:
                text += f", followed by {followers[0]}"
            else:
                text += f", followed by {followers[0]} and {followers[1]}"
        text += "."
        if distinct > len(counts.head(3)):
            text = f"{label} has {distinct:,} distinct values; " + text
        return ProviderAnswer(text, sources, True)

    # -- missing data ----------------------------------------------------

    def _missing(self, frame: pd.DataFrame, columns: list[str], q: str) -> ProviderAnswer:
        total_rows = int(len(frame))
        if total_rows == 0:
            return ProviderAnswer(
                "This dataset is empty — there are no rows to check for missing values.",
                ["Column profile"],
                True,
            )
        matches = _match_columns(q, columns)
        if len(matches) == 1:
            column = matches[0]
            label = _readable(column)
            missing = int(frame[column].isna().sum())
            if total_rows == 0:
                return ProviderAnswer(
                    f"{label} has no rows to check for missing values.",
                    ["Column profile"],
                    True,
                )
            pct = missing / total_rows * 100
            if missing == 0:
                return ProviderAnswer(
                    f"{label} has no missing values across {_rows(total_rows)}.",
                    ["Column profile"],
                    True,
                )
            return ProviderAnswer(
                f"{label} has {missing:,} missing {'value' if missing == 1 else 'values'} "
                f"({_pct(pct)} of {_rows(total_rows)}).",
                ["Column profile"],
                True,
            )

        counts = [(column, int(frame[column].isna().sum())) for column in columns]
        flagged = [(column, count) for column, count in counts if count > 0]
        if not flagged:
            return ProviderAnswer(
                f"No missing values across {len(columns):,} columns and {_rows(total_rows)}.",
                ["Column profile"],
                True,
            )
        flagged.sort(key=lambda item: item[1], reverse=True)
        if len(flagged) == 1:
            column, count = flagged[0]
            pct = count / total_rows * 100 if total_rows else 0.0
            text = (
                f"1 of {len(columns):,} columns has missing values: "
                f"{_readable(column)} ({count:,} missing, {_pct(pct)} of rows)."
            )
            return ProviderAnswer(text, ["Column profile"], True)
        shown = flagged[:4]
        bullets = []
        for column, count in shown:
            pct = count / total_rows * 100 if total_rows else 0.0
            bullets.append(f"{_readable(column)}: {count:,} missing ({_pct(pct)} of rows)")
        if len(flagged) > len(shown):
            bullets.append(f"Other columns: {len(flagged) - len(shown):,} more with missing")
        total_missing = sum(count for _column, count in flagged)
        cells = total_rows * len(columns)
        if len(bullets) < 5:
            cell_pct = (total_missing / cells * 100.0) if cells else 0.0
            bullets.append(f"Total missing: {total_missing:,} cells ({_pct(cell_pct)})")
        lead = f"Missing values ({len(flagged):,} of {len(columns):,} columns):"
        return _list_answer(lead, bullets, ["Column profile"], True)
