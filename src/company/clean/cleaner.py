"""Deterministic, fully logged cleaning rules (no LLM)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

_DATE_HINT = re.compile(r"[-/:\s]")
_MONTH_NAMES = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)


@dataclass
class CleaningAction:
    rule: str
    column: str | None
    rows_affected: int
    detail: str


@dataclass
class CleanResult:
    frame: pd.DataFrame
    actions: list[CleaningAction] = field(default_factory=list)


def _is_string_dtype(dtype) -> bool:
    return pd.api.types.is_object_dtype(dtype) or isinstance(dtype, pd.StringDtype)


def _is_text_like(series: pd.Series) -> bool:
    return _is_string_dtype(series.dtype) or isinstance(series.dtype, pd.CategoricalDtype)


def _trim_values(series: pd.Series) -> tuple[pd.Series, int]:
    changed = 0
    out = []
    for value in series:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped != value:
                changed += 1
            out.append(stripped)
        else:
            out.append(value)
    return pd.Series(out, index=series.index, dtype=object), changed


def _numeric_fraction(series: pd.Series) -> tuple[pd.Series, float]:
    text = series.map(lambda v: v.strip() if isinstance(v, str) else v)
    converted = pd.to_numeric(text, errors="coerce")
    non_null = series.notna().sum()
    if non_null == 0:
        return converted, 0.0
    return converted, converted.notna().sum() / non_null


def _date_fraction(series: pd.Series) -> tuple[pd.Series | None, float]:
    non_null = series.dropna()
    if non_null.empty:
        return None, 0.0
    text = non_null.map(lambda v: v.strip() if isinstance(v, str) else v)
    as_str = text.astype(str)
    hinted = as_str.str.contains(_DATE_HINT) | as_str.str.contains(_MONTH_NAMES)
    if float(hinted.mean()) < 0.5:
        return None, 0.0
    try:
        parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    except (ValueError, TypeError):
        return None, 0.0
    valid = parsed.notna().sum()
    return parsed, float(valid / len(non_null))


def clean_frame(frame: pd.DataFrame) -> CleanResult:
    """Apply deterministic cleaning rules and log every change with rows affected."""
    df = frame.copy(deep=True)
    actions: list[CleaningAction] = []

    if not isinstance(df.index, pd.RangeIndex) or df.index.start != 0:
        df = df.reset_index(drop=True)

    # Normalise categorical columns to object so text rules can run on them.
    for col in df.columns:
        if isinstance(df[col].dtype, pd.CategoricalDtype):
            df[col] = df[col].astype(object)

    # 1. Trim whitespace.
    for col in df.columns:
        if _is_text_like(df[col]):
            trimmed, changed = _trim_values(df[col])
            df[col] = trimmed
            if changed > 0:
                actions.append(
                    CleaningAction(
                        rule="trim_whitespace",
                        column=str(col),
                        rows_affected=int(changed),
                        detail=(
                            f"Trimmed leading/trailing whitespace in {changed} value(s) of '{col}'"
                        ),
                    )
                )

    # 2. Empty / whitespace-only strings -> missing.
    for col in df.columns:
        if _is_text_like(df[col]):
            series = df[col]
            empty_mask = series.map(lambda v: isinstance(v, str) and v.strip() == "")
            n_empty = int(empty_mask.sum())
            if n_empty > 0:
                series = series.mask(empty_mask, other=None)
                df[col] = series.astype(object)
                actions.append(
                    CleaningAction(
                        rule="empty_to_missing",
                        column=str(col),
                        rows_affected=n_empty,
                        detail=(
                            f"Converted {n_empty} empty/whitespace string(s) in '{col}' to missing"
                        ),
                    )
                )

    # 3. Drop exact duplicate rows.
    n_dupes = int(df.duplicated().sum())
    if n_dupes > 0:
        df = df.drop_duplicates().reset_index(drop=True)
        actions.append(
            CleaningAction(
                rule="drop_duplicates",
                column=None,
                rows_affected=n_dupes,
                detail=f"Removed {n_dupes} exact duplicate row(s)",
            )
        )

    # 4. Coerce mostly-numeric and date-like text columns.
    for col in df.columns:
        series = df[col]
        if not _is_text_like(series):
            continue
        non_null = series.dropna()
        if non_null.empty:
            continue

        numeric, num_frac = _numeric_fraction(series)
        if num_frac >= 0.8:
            invalid = int((series.notna() & numeric.isna()).sum())
            df[col] = numeric
            if invalid > 0:
                actions.append(
                    CleaningAction(
                        rule="coerce_type",
                        column=str(col),
                        rows_affected=invalid,
                        detail=(
                            f"Coerced '{col}' to numeric; {invalid} invalid value(s) set to missing"
                        ),
                    )
                )
            continue

        parsed, date_frac = _date_fraction(series)
        if parsed is not None and date_frac >= 0.8:
            invalid = int(parsed.isna().sum() - series.isna().sum())
            df[col] = parsed
            if invalid > 0:
                actions.append(
                    CleaningAction(
                        rule="coerce_type",
                        column=str(col),
                        rows_affected=invalid,
                        detail=(
                            f"Coerced '{col}' to datetime; {invalid} invalid "
                            "value(s) set to missing"
                        ),
                    )
                )

    # 5. Fill missing values: numeric -> median, text/categorical -> "Unknown",
    #    datetime -> most frequent date, boolean -> most frequent value.
    for col in df.columns:
        series = df[col]
        n_missing = int(series.isna().sum())
        if n_missing == 0:
            continue

        if pd.api.types.is_bool_dtype(series.dtype):
            mode = series.dropna().mode()
            if not mode.empty:
                fill_value = bool(mode.iloc[0])
                df[col] = series.fillna(fill_value)
                actions.append(
                    CleaningAction(
                        rule="fill_missing",
                        column=str(col),
                        rows_affected=n_missing,
                        detail=(
                            f"Filled {n_missing} missing value(s) in '{col}' with {fill_value}"
                        ),
                    )
                )
        elif pd.api.types.is_numeric_dtype(series.dtype):
            median = series.dropna().median()
            if pd.notna(median):
                fill_value = float(median)
                if isinstance(series.dtype, pd.Int64Dtype):
                    fill_value = int(round(fill_value))
                df[col] = series.fillna(fill_value)
                actions.append(
                    CleaningAction(
                        rule="fill_missing",
                        column=str(col),
                        rows_affected=n_missing,
                        detail=(
                            f"Filled {n_missing} missing value(s) in '{col}' with "
                            f"median {round(fill_value, 4)}"
                        ),
                    )
                )
        elif pd.api.types.is_datetime64_any_dtype(series.dtype):
            mode = series.dropna().mode()
            if not mode.empty:
                fill_value = mode.iloc[0]
                df[col] = series.fillna(fill_value)
                label = fill_value.strftime("%Y-%m-%d")
                actions.append(
                    CleaningAction(
                        rule="fill_missing",
                        column=str(col),
                        rows_affected=n_missing,
                        detail=(
                            f"Filled {n_missing} missing value(s) in '{col}' with "
                            f"most frequent date {label}"
                        ),
                    )
                )
        else:
            df[col] = series.fillna("Unknown")
            actions.append(
                CleaningAction(
                    rule="fill_missing",
                    column=str(col),
                    rows_affected=n_missing,
                    detail=(f"Filled {n_missing} missing value(s) in '{col}' with 'Unknown'"),
                )
            )

    return CleanResult(frame=df.reset_index(drop=True), actions=actions)
