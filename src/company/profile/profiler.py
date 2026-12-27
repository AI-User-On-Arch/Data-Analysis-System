"""Profile a DataFrame: dtypes, semantic types, missingness, ranges."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

_DATE_HINT = re.compile(r"[-/:\s]")
_MONTH_NAMES = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)


@dataclass
class ColumnProfile:
    name: str
    dtype: str
    semantic_type: str
    count: int
    missing: int
    missing_pct: float
    distinct: int
    examples: list
    min: Any | None = None
    max: Any | None = None
    mean: float | None = None


@dataclass
class DataProfile:
    row_count: int
    column_count: int
    duplicate_rows: int
    columns: list[ColumnProfile]


def _is_string_dtype(dtype: Any) -> bool:
    return pd.api.types.is_object_dtype(dtype) or isinstance(dtype, pd.StringDtype)


def _json_scalar(value: Any) -> Any:
    """Convert one scalar into a JSON-safe Python value."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, pd.Timestamp):
        if value.hour == 0 and value.minute == 0 and value.second == 0:
            return value.strftime("%Y-%m-%d")
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return value
    if isinstance(value, (bool, int, str)):
        return value
    return str(value)


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return round(number, digits)


def _numeric_candidate(series: pd.Series) -> pd.Series:
    """Coerce an object/string series to numeric (whitespace-trimmed first)."""
    text = series.map(lambda v: v.strip() if isinstance(v, str) else v)
    return pd.to_numeric(text, errors="coerce")


def _looks_like_dates(series: pd.Series) -> pd.Series | None:
    """Return parsed datetimes when the series looks mostly date-like."""
    non_null = series.dropna()
    if non_null.empty:
        return None
    text = non_null.map(lambda v: v.strip() if isinstance(v, str) else v)
    as_str = text.astype(str)
    hinted = as_str.str.contains(_DATE_HINT) | as_str.str.contains(_MONTH_NAMES)
    if hinted.mean() < 0.5:
        return None
    try:
        parsed = pd.to_datetime(text, errors="coerce", format="mixed")
    except (ValueError, TypeError):
        return None
    valid = parsed.notna().sum()
    if valid == 0 or valid / len(non_null) < 0.8:
        return None
    return parsed


def _semantic_type(series: pd.Series) -> tuple[str, pd.Series | None]:
    """Return (semantic_type, converted numeric series for min/max/mean)."""
    dtype = series.dtype
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean", None
    if pd.api.types.is_numeric_dtype(dtype):
        return "numeric", series
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "datetime", None
    if _is_string_dtype(dtype) or isinstance(dtype, pd.CategoricalDtype):
        non_null = series.dropna()
        if non_null.empty:
            return "categorical", None
        numeric = _numeric_candidate(series)
        if numeric.notna().sum() / len(non_null) >= 0.8:
            return "numeric", numeric
        if _looks_like_dates(series) is not None:
            return "datetime", None
        distinct = non_null.nunique()
        limit = max(25, int(len(non_null) * 0.3))
        return ("categorical" if distinct <= limit else "text"), None
    return "text", None


def profile_frame(frame: pd.DataFrame) -> DataProfile:
    """Profile every column of a frame into JSON-safe statistics."""
    total = int(len(frame))
    columns: list[ColumnProfile] = []

    for name in frame.columns:
        series = frame[name]
        dtype_str = str(series.dtype)
        semantic, numeric = _semantic_type(series)
        non_null = series.dropna()
        count = int(len(non_null))
        missing = total - count
        missing_pct = round((missing / total * 100.0) if total else 0.0, 2)
        distinct = int(non_null.nunique())

        examples: list = []
        if semantic == "numeric" and numeric is not None:
            raw_examples = numeric.dropna()
        else:
            raw_examples = non_null
        if semantic == "datetime":
            parsed = _looks_like_dates(series)
            raw_examples = parsed.dropna() if parsed is not None else non_null
        seen: list = []
        for value in raw_examples.head(200):
            safe = _json_scalar(value)
            if safe is not None and safe not in seen:
                seen.append(safe)
            if len(seen) >= 3:
                break
        examples = seen

        min_value: Any = None
        max_value: Any = None
        mean_value: float | None = None

        if semantic == "numeric" and numeric is not None:
            valid = numeric.dropna()
            if not valid.empty:
                min_value = _json_scalar(valid.min())
                max_value = _json_scalar(valid.max())
                mean_value = _round(valid.mean())
                if isinstance(min_value, float) and min_value.is_integer():
                    min_value = int(min_value)
                if isinstance(max_value, float) and max_value.is_integer():
                    max_value = int(max_value)
        elif semantic == "datetime":
            parsed = _looks_like_dates(series)
            if parsed is not None and parsed.notna().any():
                min_value = _json_scalar(parsed.min())
                max_value = _json_scalar(parsed.max())

        columns.append(
            ColumnProfile(
                name=str(name),
                dtype=dtype_str,
                semantic_type=semantic,
                count=count,
                missing=int(missing),
                missing_pct=missing_pct,
                distinct=distinct,
                examples=examples,
                min=min_value,
                max=max_value,
                mean=mean_value,
            )
        )

    duplicate_rows = int(frame.duplicated().sum()) if total else 0
    return DataProfile(
        row_count=total,
        column_count=int(len(frame.columns)),
        duplicate_rows=duplicate_rows,
        columns=columns,
    )
