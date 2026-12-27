"""Automatic statistical analysis and chart spec selection (no LLM)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from pandas.api.types import (
    is_bool_dtype,
    is_datetime64_any_dtype,
    is_numeric_dtype,
)

VALID_KINDS = {"histogram", "bar", "line", "scatter", "box", "heatmap"}
VALID_AGGREGATIONS = {"sum", "mean", "count"}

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
_CATEGORY_PRIORITY = (
    "region",
    "category",
    "segment",
    "type",
    "channel",
    "group",
    "status",
    "product",
)
_ACRONYM_WORDS = {
    "arr",
    "api",
    "arpu",
    "cac",
    "cpc",
    "cpm",
    "csat",
    "ctr",
    "kpi",
    "ltv",
    "mrr",
    "nps",
    "roi",
    "sku",
    "sla",
    "url",
}


def _display_col(name: Any) -> str:
    """Human-readable column label: underscores/dashes to spaces, known acronyms up."""
    text = re.sub(r"[_\-]+", " ", str(name or "")).strip()
    if not text:
        return ""
    return " ".join(
        word.upper() if word.lower() in _ACRONYM_WORDS else word for word in text.split()
    )


def _title_col(name: Any) -> str:
    text = _display_col(name)
    return text[:1].upper() + text[1:] if text else text


@dataclass
class ChartSpec:
    id: str
    kind: str
    title: str
    x: str | None
    y: str | None = None
    aggregation: str | None = None
    group_by: str | None = None
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class KeyValue:
    label: str
    value: Any
    unit: str | None = None


@dataclass
class AnalysisResult:
    key_values: list[KeyValue]
    chart_specs: list[ChartSpec]
    insights: list[str]
    summary_stats: dict[str, Any]


# ---------------------------------------------------------------------------
# small JSON-safe helpers


def _round(value: Any, digits: int = 4) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _label(value: Any) -> str | None:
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
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _date_str(value: Any) -> str | None:
    if value is None:
        return None
    try:
        ts = pd.Timestamp(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(ts):
        return None
    if ts.hour == 0 and ts.minute == 0 and ts.second == 0:
        return ts.strftime("%Y-%m-%d")
    return ts.isoformat()


def _fmt(value: Any) -> str:
    number = _to_float(value)
    if number is None:
        return "n/a"
    return f"{number:,.2f}"


def _is_id_name(name: str) -> bool:
    lower = name.strip().lower()
    return lower == "id" or lower.endswith("_id") or lower.endswith(" id")


def _agg_for(column: str) -> str:
    lower = column.lower()
    return "mean" if any(hint in lower for hint in _RATIO_HINTS) else "sum"


def _preferred_measure(measures: list[str]) -> str:
    if not measures:
        return ""
    for hint in _MEASURE_HINTS:
        for col in measures:
            if hint in col.lower():
                return col
    return measures[0]


def _preferred_category(cats: list[str]) -> str:
    if not cats:
        return ""
    for hint in _CATEGORY_PRIORITY:
        for col in cats:
            if hint in col.lower():
                return col
    return cats[0]


def _ordered_categories(cats: list[str]) -> list[str]:
    """All categorical columns in preference order (most decision-relevant first)."""
    remaining = list(cats)
    ordered: list[str] = []
    while remaining:
        choice = _preferred_category(remaining)
        ordered.append(choice)
        remaining.remove(choice)
    return ordered


def _default_bins(series: pd.Series) -> int:
    values = pd.to_numeric(series, errors="coerce").dropna()
    n = int(len(values))
    if n == 0:
        return 10
    return int(min(35, max(5, round(math.sqrt(n) * 1.5))))


# ---------------------------------------------------------------------------
# statistics


def _numeric_stats(series: pd.Series) -> dict[str, Any]:
    raw = pd.to_numeric(series, errors="coerce")
    values = raw.dropna().astype(float)
    n = int(len(values))
    missing = int(raw.isna().sum())
    if n == 0:
        return {
            "count": 0,
            "missing": missing,
            "mean": None,
            "median": None,
            "std": None,
            "min": None,
            "max": None,
            "sum": None,
            "q25": None,
            "q75": None,
            "outliers": 0,
            "outlier_pct": 0.0,
        }
    q1 = float(values.quantile(0.25))
    q3 = float(values.quantile(0.75))
    iqr = q3 - q1
    if iqr > 0:
        outliers = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum())
    else:
        outliers = 0
    return {
        "count": n,
        "missing": missing,
        "mean": _round(values.mean()),
        "median": _round(values.median()),
        "std": _round(values.std()) if n > 1 else None,
        "min": _round(values.min()),
        "max": _round(values.max()),
        "sum": _round(values.sum()),
        "q25": _round(q1),
        "q75": _round(q3),
        "outliers": outliers,
        "outlier_pct": round(outliers / n * 100.0, 2),
    }


def _category_stats(series: pd.Series, total_rows: int) -> dict[str, Any]:
    labels = series.map(_label).dropna()
    counts = labels.value_counts()
    distinct = int(counts.size)
    top = str(counts.index[0]) if distinct else None
    top_count = int(counts.iloc[0]) if distinct else 0
    top_pct = round(top_count / total_rows * 100.0, 2) if total_rows else 0.0
    return {
        "distinct": distinct,
        "missing": int(series.isna().sum()),
        "top": top,
        "top_count": top_count,
        "top_pct": top_pct,
    }


def _corr_pairs(df: pd.DataFrame, cols: list[str]) -> list[dict[str, Any]]:
    pairs: list[dict[str, Any]] = []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            a = pd.to_numeric(df[cols[i]], errors="coerce")
            b = pd.to_numeric(df[cols[j]], errors="coerce")
            mask = a.notna() & b.notna()
            if int(mask.sum()) < 3:
                continue
            av, bv = a[mask], b[mask]
            if av.nunique() < 2 or bv.nunique() < 2:
                continue
            r = av.corr(bv)
            r_val = _to_float(r)
            if r_val is None:
                continue
            pairs.append(
                {
                    "x": cols[i],
                    "y": cols[j],
                    "r": round(r_val, 4),
                    "n": int(mask.sum()),
                }
            )
    pairs.sort(key=lambda item: (-abs(item["r"]), item["x"], item["y"]))
    return pairs


def _group_stats(
    df: pd.DataFrame, cat_col: str, measure_col: str, agg: str
) -> dict[str, Any] | None:
    groups = df[cat_col].map(_label)
    values = pd.to_numeric(df[measure_col], errors="coerce")
    work = pd.DataFrame({"group": groups, "value": values})
    if agg == "count":
        work = work[work["group"].notna()]
    else:
        work = work.dropna()
    if work.empty:
        return None
    if agg == "count":
        grouped = work.groupby("group").size()
    else:
        grouped = work.groupby("group")["value"].agg(agg)
    grouped = grouped.sort_values(ascending=False)
    total = _to_float(grouped.sum()) if agg == "sum" else None
    items = [
        {"group": str(k), "value": _round(v), "count": int(_count_for(work, k))}
        for k, v in grouped.head(12).items()
    ]
    return {
        "category": cat_col,
        "measure": measure_col,
        "aggregation": agg,
        "total": _round(total),
        "groups": items,
    }


def _count_for(work: pd.DataFrame, group: Any) -> int:
    return int((work["group"] == group).sum())


def _trend_stats(
    df: pd.DataFrame, date_col: str, measure_col: str, agg: str
) -> dict[str, Any] | None:
    dates = df[date_col]
    if not is_datetime64_any_dtype(dates.dtype):
        dates = pd.to_datetime(dates, errors="coerce", format="mixed")
    values = pd.to_numeric(df[measure_col], errors="coerce")
    work = pd.DataFrame({"date": dates, "value": values}).dropna()
    if len(work) < 2:
        return None
    distinct_dates = int(work["date"].nunique())
    if distinct_dates > 60:
        work["period"] = work["date"].dt.strftime("%Y-%m")
        granularity = "month"
    else:
        work["period"] = work["date"].dt.strftime("%Y-%m-%d")
        granularity = "day"
    grouped = work.groupby("period")["value"].agg(agg).sort_index()
    if len(grouped) < 2:
        return None
    split = len(grouped) // 2
    first = float(grouped.iloc[:split].mean())
    second = float(grouped.iloc[split:].mean())
    change_pct = round((second - first) / abs(first) * 100.0, 2) if first != 0 else None
    return {
        "date_column": date_col,
        "measure": measure_col,
        "aggregation": agg,
        "granularity": granularity,
        "periods": int(len(grouped)),
        "first_half_avg": _round(first),
        "second_half_avg": _round(second),
        "change_pct": change_pct,
        "start": _date_str(work["date"].min()),
        "end": _date_str(work["date"].max()),
    }


def _datetime_stats(series: pd.Series) -> dict[str, Any]:
    parsed = series
    if not is_datetime64_any_dtype(parsed.dtype):
        parsed = pd.to_datetime(parsed, errors="coerce", format="mixed")
    valid = parsed.dropna()
    if valid.empty:
        return {"min": None, "max": None, "distinct": 0, "span_days": None}
    span = (valid.max() - valid.min()).days
    return {
        "min": _date_str(valid.min()),
        "max": _date_str(valid.max()),
        "distinct": int(valid.nunique()),
        "span_days": int(span) if span is not None else None,
    }


# ---------------------------------------------------------------------------
# main entry point


def analyze(frame: pd.DataFrame, *, max_charts: int = 16) -> AnalysisResult:
    """Analyze a cleaned frame and return key values, chart specs, insights."""
    df = frame.copy()
    df.columns = [str(col) for col in df.columns]
    try:
        chart_limit = max(0, int(max_charts))
    except (TypeError, ValueError):
        chart_limit = 16

    n_rows, n_cols = int(df.shape[0]), int(df.shape[1])
    columns = list(df.columns)

    numeric_all = [
        c for c in df.columns if is_numeric_dtype(df[c].dtype) and not is_bool_dtype(df[c].dtype)
    ]
    date_cols = [c for c in df.columns if is_datetime64_any_dtype(df[c].dtype)]
    cat_cols: list[str] = []
    text_cols: list[str] = []
    for col in df.columns:
        if col in numeric_all or col in date_cols:
            continue
        distinct = int(df[col].dropna().nunique())
        if 2 <= distinct <= 30:
            cat_cols.append(col)
        else:
            text_cols.append(col)

    id_columns = [c for c in numeric_all if _is_id_name(c)]
    has_real_measures = any(c not in id_columns for c in numeric_all)
    identifier_cols = id_columns if has_real_measures else []
    measure_cols = [c for c in numeric_all if c not in identifier_cols]

    total_cells = n_rows * n_cols
    missing_values = int(df.isna().sum().sum()) if total_cells else 0
    missing_pct = round(missing_values / total_cells * 100.0, 2) if total_cells else 0.0
    duplicate_rows = int(df.duplicated().sum()) if n_rows else 0

    numeric_summary = {col: _numeric_stats(df[col]) for col in measure_cols}
    cat_summary = {col: _category_stats(df[col], n_rows) for col in cat_cols}
    datetime_summary = {col: _datetime_stats(df[col]) for col in date_cols}
    corr_cols = measure_cols[:12]
    corr_pairs = _corr_pairs(df, corr_cols)

    primary_measure = _preferred_measure(measure_cols)
    cat_order = _ordered_categories(cat_cols)
    primary_cat = cat_order[0] if cat_order else ""
    secondary_cat = cat_order[1] if len(cat_order) > 1 else ""
    measure_agg = _agg_for(primary_measure) if primary_measure else "sum"

    group_summary: dict[str, Any] | None = None
    if primary_cat and primary_measure:
        group_summary = _group_stats(df, primary_cat, primary_measure, measure_agg)

    trend: dict[str, Any] | None = None
    if date_cols and primary_measure:
        for date_col in date_cols:
            trend = _trend_stats(df, date_col, primary_measure, measure_agg)
            if trend is not None:
                break

    # -- key values ---------------------------------------------------------
    key_values: list[KeyValue] = [
        KeyValue(label="Rows", value=n_rows),
        KeyValue(label="Columns", value=n_cols),
        KeyValue(label="Duplicate rows", value=duplicate_rows),
        KeyValue(label="Missing cells", value=missing_values),
    ]
    if primary_measure and numeric_summary[primary_measure]["count"] > 0:
        stats = numeric_summary[primary_measure]
        measure_label = _display_col(primary_measure)
        key_values.append(KeyValue(label=f"Total {measure_label}", value=stats["sum"]))
        key_values.append(KeyValue(label=f"Average {measure_label}", value=stats["mean"]))
    if date_cols:
        dt_stats = datetime_summary[date_cols[0]]
        if dt_stats["min"] and dt_stats["max"]:
            key_values.append(
                KeyValue(
                    label="Date range",
                    value=f"{dt_stats['min']} to {dt_stats['max']}",
                )
            )
    if trend is not None and trend.get("change_pct") is not None:
        key_values.append(KeyValue(label="Period growth", value=trend["change_pct"], unit="%"))
    if primary_measure and numeric_summary[primary_measure]["count"] > 0:
        key_values.append(
            KeyValue(label="Outliers", value=int(numeric_summary[primary_measure]["outliers"]))
        )
    if primary_cat:
        cs = cat_summary[primary_cat]
        if cs["top"] is not None:
            key_values.append(KeyValue(label=f"Top {_display_col(primary_cat)}", value=cs["top"]))
    if secondary_cat:
        cs2 = cat_summary[secondary_cat]
        if cs2["top"] is not None:
            key_values.append(
                KeyValue(label=f"Top {_display_col(secondary_cat)}", value=cs2["top"])
            )

    # -- chart specs --------------------------------------------------------
    specs: list[ChartSpec] = []
    seen: set[tuple[Any, ...]] = set()

    def add(
        kind: str,
        title: str,
        x: str | None,
        y: str | None = None,
        aggregation: str | None = None,
        group_by: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> None:
        if kind not in VALID_KINDS:
            return
        if aggregation not in VALID_AGGREGATIONS and aggregation is not None:
            return
        if len(specs) >= chart_limit:
            return
        params_dict = dict(params or {})
        key = (
            kind,
            x,
            y,
            aggregation,
            group_by,
            params_dict.get("mode"),
            params_dict.get("topic"),
        )
        if key in seen:
            return
        seen.add(key)
        specs.append(
            ChartSpec(
                id=f"chart-{len(specs) + 1}",
                kind=kind,
                title=title,
                x=x,
                y=y,
                aggregation=aggregation,
                group_by=group_by,
                params=params_dict,
            )
        )

    if n_rows > 0 and n_cols > 0:
        ordered_measures = (
            [primary_measure] + [c for c in measure_cols if c != primary_measure]
            if primary_measure
            else list(measure_cols)
        )
        product_cat = next(
            (
                c
                for c in cat_order
                if any(hint in c.lower() for hint in ("product", "item", "sku", "service"))
            ),
            "",
        )
        primary_word = "Total" if measure_agg == "sum" else "Average"
        date_col = date_cols[0] if date_cols else ""
        period_gran = "day"
        if date_col:
            distinct_dates = int(pd.to_datetime(df[date_col], errors="coerce").dropna().nunique())
            period_gran = "month" if distinct_dates > 60 else "day"
        period_word = "Monthly" if period_gran == "month" else "Daily"
        measure_label = _display_col(primary_measure)
        primary_cat_label = _display_col(primary_cat)
        secondary_cat_label = _display_col(secondary_cat)
        product_cat_label = _display_col(product_cat)

        # 1. Trend line: primary measure over time (count line when no measure).
        if date_col and primary_measure:
            add(
                "line",
                f"{primary_word} {measure_label} over time",
                x=date_col,
                y=primary_measure,
                aggregation=measure_agg,
                params={"topic": "trend_primary", "granularity": "auto"},
            )
        elif date_col:
            add(
                "line",
                "Record count over time",
                x=date_col,
                y=None,
                aggregation="count",
                params={"topic": "trend_count", "granularity": "auto"},
            )

        # 2. Growth by period bar (monthly/daily).
        if date_col and primary_measure:
            add(
                "bar",
                f"{period_word} {primary_word.lower()} {measure_label}",
                x=date_col,
                y=primary_measure,
                aggregation=measure_agg,
                params={"topic": "growth_period", "granularity": period_gran, "top_n": 24},
            )

        # 3. Primary metric by main category.
        if primary_measure and primary_cat:
            add(
                "bar",
                f"{primary_word} {measure_label} by {primary_cat_label}",
                x=primary_cat,
                y=primary_measure,
                aggregation=measure_agg,
                params={"topic": "group_primary", "top_n": 12},
            )

        # 4. Primary metric by secondary category.
        if primary_measure and secondary_cat:
            add(
                "bar",
                f"{primary_word} {measure_label} by {secondary_cat_label}",
                x=secondary_cat,
                y=primary_measure,
                aggregation=measure_agg,
                params={"topic": "group_secondary", "top_n": 12},
            )

        # 5. Product contribution (only when product is its own column).
        if primary_measure and product_cat and product_cat not in (primary_cat, secondary_cat):
            add(
                "bar",
                f"{primary_word} {measure_label} by {product_cat_label}",
                x=product_cat,
                y=primary_measure,
                aggregation=measure_agg,
                params={"topic": "group_product", "top_n": 10},
            )

        # 6. Average primary metric by main category.
        if primary_measure and primary_cat:
            add(
                "bar",
                f"Average {measure_label} by {primary_cat_label}",
                x=primary_cat,
                y=primary_measure,
                aggregation="mean",
                params={"topic": "group_avg_primary", "top_n": 12},
            )

        # 7. Histograms for up to two numeric measures.
        for col in ordered_measures[:2]:
            add(
                "histogram",
                f"Distribution of {_display_col(col)}",
                x=col,
                params={"topic": "distribution", "bins": _default_bins(df[col])},
            )

        # 8. Category frequency bars (up to three) + composition bar.
        for col in cat_order[:3]:
            add(
                "bar",
                f"Record count by {_display_col(col)}",
                x=col,
                y=None,
                aggregation="count",
                params={"topic": "category_counts", "top_n": 12},
            )
        if len(cat_order) >= 2:
            add(
                "bar",
                f"Record count by {_display_col(cat_order[0])} and {_display_col(cat_order[1])}",
                x=cat_order[0],
                y=None,
                aggregation="count",
                group_by=cat_order[1],
                params={"topic": "composition", "top_n": 10},
            )

        # 9. Box plots for outliers / spread.
        if primary_measure and primary_cat:
            add(
                "box",
                f"{_title_col(primary_measure)} by {primary_cat_label}",
                x=primary_cat,
                y=primary_measure,
                params={"topic": "box_primary_group", "top_n": 10},
            )
        if primary_measure:
            add(
                "box",
                f"{_title_col(primary_measure)} spread",
                x=primary_measure,
                y=None,
                params={"topic": "box_primary"},
            )

        # 10. Correlation heatmap + strongest-pair scatter.
        if len(measure_cols) >= 2:
            add(
                "heatmap",
                "Correlation heatmap",
                x=corr_cols[0],
                y=None,
                params={
                    "topic": "correlation_heatmap",
                    "mode": "correlation",
                    "columns": corr_cols,
                },
            )
        if len(measure_cols) >= 2 and corr_pairs:
            pair = corr_pairs[0]
            add(
                "scatter",
                f"{_title_col(pair['y'])} vs {_display_col(pair['x'])}",
                x=pair["x"],
                y=pair["y"],
                params={"topic": "scatter_pair", "correlation": pair["r"]},
            )

        # 11. Extra box/scatter views when budget remains.
        other_measures = [c for c in ordered_measures if c != primary_measure]
        if other_measures:
            add(
                "box",
                f"{_title_col(other_measures[0])} spread",
                x=other_measures[0],
                y=None,
                params={"topic": "box_secondary"},
            )
        if len(measure_cols) >= 3 and len(corr_pairs) >= 2:
            pair2 = corr_pairs[1]
            add(
                "scatter",
                f"{_title_col(pair2['y'])} vs {_display_col(pair2['x'])}",
                x=pair2["x"],
                y=pair2["y"],
                params={"topic": "scatter_pair_2", "correlation": pair2["r"]},
            )

        # Safety fallback: always try to emit at least one chart for non-empty data.
        if not specs and chart_limit > 0:
            if date_cols:
                add(
                    "line",
                    "Record count over time",
                    x=date_cols[0],
                    y=None,
                    aggregation="count",
                    params={"topic": "trend_count", "granularity": "auto"},
                )
            elif cat_cols:
                add(
                    "bar",
                    f"Record count by {_display_col(cat_order[0])}",
                    x=cat_order[0],
                    y=None,
                    aggregation="count",
                    params={"topic": "category_counts", "top_n": 12},
                )
            elif numeric_all:
                add(
                    "histogram",
                    f"Distribution of {_display_col(numeric_all[0])}",
                    x=numeric_all[0],
                    params={
                        "topic": "distribution",
                        "bins": _default_bins(df[numeric_all[0]]),
                    },
                )
            elif text_cols:
                add(
                    "bar",
                    f"Record count by {_display_col(text_cols[0])}",
                    x=text_cols[0],
                    y=None,
                    aggregation="count",
                    params={"topic": "category_counts", "top_n": 12},
                )

    # -- insights -----------------------------------------------------------
    insights: list[str] = []
    if n_rows == 0:
        insights.append("Dataset is empty (0 rows); no analysis could be computed.")
    elif n_cols == 0:
        insights.append("Dataset has no columns; no analysis could be computed.")
    else:
        if n_rows < 5:
            insights.append(
                f"Dataset is very small ({n_rows} row(s)); findings are indicative only."
            )
        insights.append(
            f"Dataset has {n_rows:,} rows across {n_cols:,} columns "
            f"({len(measure_cols)} numeric, {len(cat_cols)} categorical, "
            f"{len(date_cols)} date)."
        )

        if missing_values or duplicate_rows:
            parts = []
            if missing_values:
                parts.append(f"{missing_values:,} missing cells ({missing_pct}%)")
            if duplicate_rows:
                parts.append(f"{duplicate_rows:,} duplicate rows")
            insights.append("Data quality: " + " and ".join(parts) + ".")
        else:
            insights.append("No missing values or duplicate rows.")

        measure_display = _display_col(primary_measure) or "value"
        if primary_measure and numeric_summary[primary_measure]["count"] > 0:
            stats = numeric_summary[primary_measure]
            if measure_agg == "sum":
                insights.append(
                    f"Total {measure_display} is {_fmt(stats['sum'])} "
                    f"(average {_fmt(stats['mean'])} per row), ranging from "
                    f"{_fmt(stats['min'])} to {_fmt(stats['max'])}."
                )
            else:
                insights.append(
                    f"Average {measure_display} is {_fmt(stats['mean'])} "
                    f"(median {_fmt(stats['median'])}), ranging from "
                    f"{_fmt(stats['min'])} to {_fmt(stats['max'])}."
                )
            if stats["outliers"] > 0:
                insights.append(
                    f"{measure_display} has {stats['outliers']} outlier value(s) "
                    f"({stats['outlier_pct']}% of rows) beyond 1.5x IQR."
                )

        if primary_cat and cat_summary[primary_cat]["top"] is not None:
            cs = cat_summary[primary_cat]
            insights.append(
                f"'{_display_col(primary_cat)}' has {cs['distinct']} distinct values; "
                f"'{cs['top']}' is most common ({cs['top_count']} rows, "
                f"{cs['top_pct']}%)."
            )

        if group_summary and group_summary["groups"] and group_summary["total"] not in (None, 0):
            top_group = group_summary["groups"][0]
            agg_word = "total" if measure_agg == "sum" else "average"
            share = _round(top_group["value"] / group_summary["total"] * 100.0, 1)
            share_text = (
                f", {share}% of the total" if measure_agg == "sum" and share is not None else ""
            )
            insights.append(
                f"By {_display_col(primary_cat)}, '{top_group['group']}' has the highest "
                f"{agg_word} {measure_display} ({_fmt(top_group['value'])}"
                f"{share_text})."
            )

        if trend is not None:
            change = trend["change_pct"]
            gran_word = "monthly" if trend["granularity"] == "month" else "daily"
            start, end = trend["start"], trend["end"]
            first, second = trend["first_half_avg"], trend["second_half_avg"]
            if change is None:
                insights.append(
                    f"Average {gran_word} {measure_display} was "
                    f"{_fmt(first)} in the first half and {_fmt(second)} in the "
                    f"second half of {start} to {end}."
                )
            elif change == 0:
                insights.append(
                    f"Average {gran_word} {measure_display} was flat at "
                    f"{_fmt(first)} between {start} and {end}."
                )
            else:
                direction = "rose" if change > 0 else "fell"
                insights.append(
                    f"Average {gran_word} {measure_display} {direction} "
                    f"{abs(change)}% from {_fmt(first)} in the first half to "
                    f"{_fmt(second)} in the second half of {start} to {end}."
                )

        if corr_pairs:
            top_pair = corr_pairs[0]
            strength_abs = abs(top_pair["r"])
            if strength_abs >= 0.7:
                strength = "strong"
            elif strength_abs >= 0.4:
                strength = "moderate"
            else:
                strength = "weak"
            direction = "positive" if top_pair["r"] > 0 else "negative"
            x_display = _display_col(top_pair["x"])
            y_display = _display_col(top_pair["y"])
            insights.append(
                f"{x_display} and {y_display} have a {strength} "
                f"{direction} correlation (r = {top_pair['r']:.2f}, "
                f"n = {top_pair['n']})."
            )

    summary_stats: dict[str, Any] = {
        "rows": n_rows,
        "columns": n_cols,
        "column_names": columns,
        "duplicate_rows": duplicate_rows,
        "missing_cells": missing_values,
        "missing_pct": missing_pct,
        "numeric_columns": measure_cols,
        "identifier_columns": identifier_cols,
        "categorical_columns": cat_cols,
        "datetime_columns": date_cols,
        "numeric": numeric_summary,
        "categorical": cat_summary,
        "datetime": datetime_summary,
        "correlations": corr_pairs[:10],
        "group_summary": group_summary,
        "trend": trend,
        "outliers": {col: numeric_summary[col]["outliers"] for col in numeric_summary},
    }

    return AnalysisResult(
        key_values=key_values,
        chart_specs=specs,
        insights=insights,
        summary_stats=summary_stats,
    )
