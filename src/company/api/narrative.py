"""Deterministic, data-derived narrative fields for the dashboard payload."""

from __future__ import annotations

import re
from typing import Any

from company.api.dashboards import DASHBOARD_SPECS
from company.api.serialization import to_jsonable

_DIAGNOSTIC_LABELS = {"rows", "columns", "duplicate rows", "missing cells"}
_DIAGNOSTIC_KINDS = {"rows", "columns", "duplicate_rows", "missing_cells"}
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


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _fmt(value: Any) -> str:
    number = _to_float(value)
    return "n/a" if number is None else f"{number:,.2f}"


def _pct(value: Any) -> str:
    number = _to_float(value)
    if number is None:
        return "n/a"
    text = f"{number:.1f}".rstrip("0").rstrip(".")
    return f"{text}%"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


def _plain_name(value: Any) -> str:
    text = re.sub(r"[_\-]+", " ", str(value or "")).strip()
    return " ".join(
        word.upper() if word.lower() in _ACRONYM_WORDS else word for word in text.split()
    )


def _resolve_column(name: str, mapping: dict[str, Any]) -> str | None:
    """Map a display label ("resolve hours") back to its raw column ("resolve_hours")."""
    if not name:
        return None
    if name in mapping:
        return name
    low = _plain_name(name).lower()
    for column in mapping:
        if _plain_name(column).lower() == low:
            return column
    return None


def _plural(count: int, word: str) -> str:
    return word if count == 1 else f"{word}s"


def _context(record: Any, labels: list[str], rows_removed: int) -> dict[str, Any]:
    analysis = getattr(record, "analysis", None)
    raw_stats = getattr(analysis, "summary_stats", None)
    stats: dict[str, Any] = raw_stats if isinstance(raw_stats, dict) else {}
    profile = getattr(record, "profile", None)

    numeric = stats.get("numeric") if isinstance(stats.get("numeric"), dict) else {}
    categorical = stats.get("categorical") if isinstance(stats.get("categorical"), dict) else {}
    datetime_stats = stats.get("datetime") if isinstance(stats.get("datetime"), dict) else {}
    group = stats.get("group_summary")
    group_summary = group if isinstance(group, dict) and group.get("groups") else None
    trend_raw = stats.get("trend")
    trend = trend_raw if isinstance(trend_raw, dict) and trend_raw else None
    corr_raw = stats.get("correlations")
    correlations = (
        [item for item in (corr_raw or []) if isinstance(item, dict)]
        if isinstance(corr_raw, list)
        else []
    )

    rows = stats.get("rows")
    if rows is None:
        rows = getattr(profile, "row_count", 0)
    cols = stats.get("columns")
    if cols is None:
        cols = getattr(profile, "column_count", 0)

    measure = ""
    category = ""
    if group_summary:
        measure = str(group_summary.get("measure") or "")
        category = str(group_summary.get("category") or "")
    if not measure and trend:
        measure = str(trend.get("measure") or "")
    if not measure:
        for label in labels:
            low = label.strip().lower()
            candidate = ""
            if low.startswith("total "):
                candidate = label.strip()[6:].strip()
            elif low.startswith("average "):
                candidate = label.strip()[8:].strip()
            if candidate:
                measure = _resolve_column(candidate, numeric) or candidate
                break
    if not category:
        for label in labels:
            if label.strip().lower().startswith("top "):
                candidate = label.strip()[4:].strip()
                category = _resolve_column(candidate, categorical) or candidate
                break

    has_quality_stats = "missing_cells" in stats or "duplicate_rows" in stats
    missing_cells = _to_int(stats.get("missing_cells"), 0)
    missing_pct = _to_float(stats.get("missing_pct")) or 0.0
    duplicate_rows = _to_int(stats.get("duplicate_rows"), 0)

    return {
        "stats": stats,
        "numeric": numeric,
        "categorical": categorical,
        "datetime": datetime_stats,
        "group_summary": group_summary,
        "trend": trend,
        "correlations": correlations,
        "rows": _to_int(rows, 0),
        "cols": _to_int(cols, 0),
        "missing_cells": missing_cells,
        "missing_pct": missing_pct,
        "duplicate_rows": duplicate_rows,
        "has_quality_stats": has_quality_stats,
        "rows_removed": int(rows_removed),
        "cleaning_actions": len(getattr(record, "clean", None) or []),
        "measure": measure,
        "category": category,
    }


# ---------------------------------------------------------------------------
# key values: tier + caption


def _kv_caption(label: str, ctx: dict[str, Any], profile: Any) -> str | None:
    low = label.strip().lower()
    try:
        if low == "rows":
            if ctx["rows_removed"] > 0:
                return f"{ctx['rows_removed']:,} rows removed"
            return f"{ctx['rows']:,} clean rows"
        if low == "columns":
            stats = ctx["stats"]
            parts = []
            for key, word in (
                ("numeric_columns", "numeric"),
                ("categorical_columns", "categorical"),
                ("datetime_columns", "date"),
            ):
                count = len(stats.get(key) or [])
                if count:
                    parts.append(f"{count} {word}")
            return ", ".join(parts) if parts else None
        if low == "duplicate rows":
            raw_dups = _to_int(getattr(profile, "duplicate_rows", 0), 0)
            if raw_dups > 0:
                return f"{raw_dups:,} in raw data"
            return "none found"
        if low == "missing cells":
            if ctx["missing_cells"] > 0:
                return f"{_pct(ctx['missing_pct'])} of cells"
            return "none found"
        if low == "period growth":
            trend = ctx["trend"]
            if trend:
                return (
                    f"from {_fmt(trend.get('first_half_avg'))} to "
                    f"{_fmt(trend.get('second_half_avg'))} across halves"
                )
            return None
        if low == "outliers":
            item = ctx["numeric"].get(ctx["measure"]) or {}
            count = _to_int(item.get("outliers"), 0)
            if count > 0:
                return f"{_pct(item.get('outlier_pct'))} of rows"
            return "none found"
        if low.startswith("total "):
            column_label = label.strip()[6:].strip()
            column = _resolve_column(column_label, ctx["numeric"]) or column_label
            item = ctx["numeric"].get(column) or {}
            if _to_float(item.get("min")) is not None and _to_float(item.get("max")) is not None:
                return f"range {_fmt(item.get('min'))} to {_fmt(item.get('max'))}"
            return None
        if low.startswith("average "):
            column_label = label.strip()[8:].strip()
            column = _resolve_column(column_label, ctx["numeric"]) or column_label
            item = ctx["numeric"].get(column) or {}
            if _to_float(item.get("median")) is not None:
                return f"median {_fmt(item.get('median'))}"
            return None
        if low == "date range":
            if ctx["datetime"]:
                first = next(iter(ctx["datetime"].values()))
                if isinstance(first, dict):
                    distinct = _to_int(first.get("distinct"), 0)
                    span = first.get("span_days")
                    if distinct and span is not None:
                        return f"{distinct:,} dates over {_to_int(span, 0):,} days"
            trend = ctx["trend"]
            if trend and trend.get("periods"):
                gran = "monthly" if trend.get("granularity") == "month" else "daily"
                return f"{_to_int(trend.get('periods'), 0):,} {gran} periods"
            return None
        if low.startswith("top "):
            column_label = label.strip()[4:].strip()
            column = _resolve_column(column_label, ctx["categorical"]) or column_label
            cat = ctx["categorical"].get(column) or {}
            if cat.get("top") is not None:
                base = f"{_pct(cat.get('top_pct'))} of rows"
                group_summary = ctx["group_summary"]
                if group_summary and str(group_summary.get("category") or "") == column:
                    groups = group_summary.get("groups") or []
                    if groups:
                        leader = groups[0]
                        if leader.get("group") != cat.get("top"):
                            leader_name = leader.get("group")
                            measure_name = _plain_name(group_summary.get("measure"))
                            return f"{base}; {leader_name} leads by {measure_name}"
                return base
            return None
    except Exception:
        return None
    return None


def build_key_values(record: Any, rows_removed: int) -> list[dict[str, Any]]:
    """Existing key values, each enriched with ``tier`` and an optional ``caption``."""
    raw_items = list(getattr(record.analysis, "key_values", None) or [])
    labels = [str(getattr(kv, "label", "") or "") for kv in raw_items]
    ctx = _context(record, labels, rows_removed)
    items: list[dict[str, Any]] = []
    for kv, label in zip(raw_items, labels):
        tier = "diagnostic" if label.strip().lower() in _DIAGNOSTIC_LABELS else "primary"
        item: dict[str, Any] = {
            "label": to_jsonable(getattr(kv, "label", None)),
            "value": to_jsonable(getattr(kv, "value", None)),
            "unit": to_jsonable(getattr(kv, "unit", None)),
            "tier": tier,
        }
        caption = _kv_caption(label, ctx, getattr(record, "profile", None))
        if caption:
            item["caption"] = caption
        items.append(item)
    return items


# ---------------------------------------------------------------------------
# insight items (parallel to insights list[str])


def build_insight_items(insights: list[Any]) -> list[dict[str, str]]:
    """Categorize existing insight sentences; texts and order stay unchanged."""
    items: list[dict[str, str]] = []
    for raw in insights or []:
        text = str(raw)
        low = text.lower()
        if "outlier" in low:
            clean = low.startswith("no outlier") or "0 outlier" in low
            category, severity = "outlier", ("ok" if clean else "attention")
        elif "missing" in low or "duplicate" in low:
            clean = low.startswith("no ") or low.startswith("0 ")
            category, severity = "quality", ("ok" if clean else "attention")
        elif "correlation" in low:
            category, severity = "correlation", "info"
        elif any(token in low for token in ("growth", "grew", "rose", "fell", "half")):
            category, severity = "trend", "info"
        elif any(token in low for token in ("most common", "highest", "top")):
            category, severity = "concentration", "info"
        else:
            category, severity = "summary", "info"
        items.append({"text": text, "category": category, "severity": severity})
    return items


# ---------------------------------------------------------------------------
# dashboards: headline + status_chips + kpi_labels


def _group_bits(
    group_summary: dict[str, Any] | None,
) -> tuple[str, float | None, float | None] | None:
    if not group_summary:
        return None
    groups = group_summary.get("groups") or []
    if not groups:
        return None
    top = groups[0]
    group = str(top.get("group"))
    value = _to_float(top.get("value"))
    total = _to_float(group_summary.get("total"))
    share = (
        round(value / total * 100.0, 2) if total not in (None, 0) and value is not None else None
    )
    return group, value, share


def _outlier_bits(ctx: dict[str, Any]) -> tuple[str, int, float] | None:
    numeric = ctx["numeric"]
    if not numeric:
        return None
    order = [ctx["measure"]] if ctx["measure"] in numeric else []
    order += [col for col in numeric if col not in order]
    first_zero: tuple[str, int, float] | None = None
    for col in order:
        item = numeric.get(col) or {}
        count = _to_int(item.get("outliers"), 0)
        pct = _to_float(item.get("outlier_pct")) or 0.0
        if count > 0:
            return col, count, pct
        if first_zero is None:
            first_zero = (col, count, pct)
    return first_zero


def _category_leads(ctx: dict[str, Any], limit: int = 2) -> list[tuple[str, str, int, float]]:
    """(top value, display column, top count, top pct) for the leading categories."""
    categorical = ctx["categorical"]
    order: list[str] = []
    if ctx["category"] in categorical:
        order.append(ctx["category"])
    order += [col for col in categorical if col not in order]
    leads: list[tuple[str, str, int, float]] = []
    for col in order:
        item = categorical.get(col) or {}
        if item.get("top") is None:
            continue
        leads.append(
            (
                str(item.get("top")),
                _plain_name(col),
                _to_int(item.get("top_count"), 0),
                _to_float(item.get("top_pct")) or 0.0,
            )
        )
        if len(leads) >= limit:
            break
    return leads


def _leads_sentence(ctx: dict[str, Any], limit: int = 2) -> str:
    parts = []
    for top, col, count, pct in _category_leads(ctx, limit):
        parts.append(f"{top} leads {col} ({count:,} {_plural(count, 'row')}, {_pct(pct)} of rows)")
    return "; ".join(parts)


def _trend_sentence(trend: dict[str, Any]) -> str:
    gran_word = "monthly" if trend.get("granularity") == "month" else "daily"
    measure = _plain_name(trend.get("measure") or "value")
    change = _to_float(trend.get("change_pct"))
    first = _fmt(trend.get("first_half_avg"))
    second = _fmt(trend.get("second_half_avg"))
    start, end = trend.get("start"), trend.get("end")
    subject = f"Average {gran_word} {measure}"
    if change is None:
        return f"{subject} was {first} in the first half and {second} in the second half."
    if change == 0:
        return f"{subject} was flat at {first} between {start} and {end}."
    verb = "rose" if change > 0 else "fell"
    return (
        f"{subject} {verb} {_pct(abs(change))} from {first} in the first half to "
        f"{second} in the second half ({start} to {end})."
    )


def _fallback_headline(
    ctx: dict[str, Any],
    insights: list[str],
    keywords: tuple[str, ...],
    title: str,
) -> str:
    for text in insights:
        low = text.lower()
        if any(keyword in low for keyword in keywords):
            return text
    if insights:
        return insights[0]
    if ctx["rows"] == 0:
        return "Dataset is empty (0 rows); no analysis could be computed."
    return f"{title} overview for {ctx['rows']:,} rows across {ctx['cols']:,} columns."


def _executive_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    bits = _group_bits(ctx["group_summary"])
    trend = ctx["trend"]
    measure = _cap(_plain_name(ctx["measure"])) or "The primary measure"
    parts: list[str] = []
    if bits:
        group, value, share = bits
        if share is not None:
            parts.append(f"{measure} is concentrated in {group} ({_pct(share)} of total)")
        else:
            parts.append(f"{measure} is highest in {group} ({_fmt(value)})")
    trend_phrase = ""
    if trend:
        change = _to_float(trend.get("change_pct"))
        if change is None:
            trend_phrase = "the first-to-second-half change is not computable"
        elif change == 0:
            trend_phrase = "it was flat from the first to the second half"
        elif change > 0:
            trend_phrase = f"it grew {_pct(change)} from the first to the second half"
        else:
            trend_phrase = f"it fell {_pct(abs(change))} from the first to the second half"
        if parts:
            parts[0] = f"{parts[0]} and {trend_phrase.removeprefix('it ')}"
        elif change is None:
            parts.append(f"{measure}: {trend_phrase}")
        else:
            parts.append(f"{measure} {trend_phrase.removeprefix('it ')}")
    if parts:
        return parts[0] + "."
    leads = _leads_sentence(ctx)
    if not ctx["numeric"]:
        if leads:
            return f"No numeric measure is available; {leads}."
        return _fallback_headline(ctx, insights, ("dataset has", "total "), "Executive")
    measure = ctx["measure"]
    stats = ctx["numeric"].get(measure) or {}
    if measure and _to_float(stats.get("sum")) is not None:
        return (
            f"Total {_plain_name(measure)} is {_fmt(stats.get('sum'))} across "
            f"{ctx['rows']:,} rows (average {_fmt(stats.get('mean'))} per row)."
        )
    if leads:
        return f"{leads[:1].upper() + leads[1:]}."
    return _fallback_headline(ctx, insights, ("dataset has", "total "), "Executive")


def _performance_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    bits = _group_bits(ctx["group_summary"])
    if bits:
        group, value, share = bits
        group_summary = ctx["group_summary"] or {}
        measure = _plain_name(group_summary.get("measure")) or "the primary measure"
        agg_word = "total" if group_summary.get("aggregation") == "sum" else "average"
        category = str(group_summary.get("category") or "group")
        distinct = _to_int((ctx["categorical"].get(category) or {}).get("distinct"), 0)
        across = f" across {distinct} {_plain_name(category)} groups" if distinct else ""
        share_text = f" ({_pct(share)} of total)" if share is not None else ""
        return f"{group} leads {agg_word} {measure} with {_fmt(value)}{share_text}{across}."
    leads = _category_leads(ctx, 2)
    if leads:
        parts = [
            f"{top} leads {col} by record count "
            f"({count:,} {_plural(count, 'row')}, {_pct(pct)} of rows)"
            for top, col, count, pct in leads
        ]
        return "; ".join(parts) + "."
    return _fallback_headline(ctx, insights, ("highest", "most common"), "Performance")


def _trends_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    sentences: list[str] = []
    if ctx["trend"]:
        sentences.append(_trend_sentence(ctx["trend"]))
    outlier = _outlier_bits(ctx)
    if outlier and outlier[1] > 0:
        col, count, pct = outlier
        sentences.append(
            f"{_cap(_plain_name(col))} has {count:,} outlier {_plural(count, 'value')} "
            f"({_pct(pct)} of rows) beyond 1.5x IQR."
        )
    if sentences:
        if len(sentences) == 1:
            return sentences[0]
        head = sentences[0].rstrip(".")
        tail = sentences[1]
        tail = tail[:1].lower() + tail[1:]
        return f"{head}; {tail}"
    leads = _leads_sentence(ctx)
    if not ctx["trend"]:
        if not ctx["numeric"]:
            if leads:
                return f"No numeric or date columns are available for trends; {leads}."
        elif leads:
            return f"No date column is available for a trend; {leads}."
        elif ctx["measure"]:
            stats = ctx["numeric"].get(ctx["measure"]) or {}
            if _to_float(stats.get("mean")) is not None:
                return (
                    f"No date column is available for a trend; average "
                    f"{_plain_name(ctx['measure'])} is {_fmt(stats.get('mean'))} "
                    f"with no outliers beyond 1.5x IQR."
                )
    return _fallback_headline(ctx, insights, ("trend", "rose", "fell", "half", "outlier"), "Trends")


def _distribution_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    numeric = ctx["numeric"]
    column = (
        ctx["measure"]
        if ctx["measure"] in numeric
        else (next(iter(numeric), "") if numeric else "")
    )
    item = numeric.get(column) or {}
    if item and _to_int(item.get("count"), 0) > 0:
        return (
            f"{_cap(_plain_name(column))} ranges from {_fmt(item.get('min'))} to "
            f"{_fmt(item.get('max'))} with a mean of {_fmt(item.get('mean'))} and a "
            f"median of {_fmt(item.get('median'))}."
        )
    if not numeric:
        leads = _leads_sentence(ctx)
        if leads:
            return f"No numeric columns are available for a distribution; {leads}."
    return _fallback_headline(
        ctx, insights, ("ranging", "average", "median", "distribution"), "Distributions"
    )


def _correlation_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    correlations = ctx["correlations"]
    if correlations:
        top = correlations[0]
        r = _to_float(top.get("r"))
        if r is not None:
            strength_abs = abs(r)
            strength = (
                "strong" if strength_abs >= 0.7 else ("moderate" if strength_abs >= 0.4 else "weak")
            )
            direction = "positive" if r > 0 else "negative"
            x = _plain_name(top.get("x"))
            x = x[:1].upper() + x[1:]
            y = _plain_name(top.get("y"))
            return (
                f"{x} and {y} have a {strength} {direction} "
                f"correlation (r = {r:.2f}, n = {top.get('n')})."
            )
    numeric = ctx["numeric"]
    if not numeric:
        return "No numeric columns are available, so no correlation can be computed."
    if len(numeric) < 2:
        only = next(iter(numeric))
        return (
            f"Only one numeric column ({_plain_name(only)}) is available, "
            f"so no correlation can be computed."
        )
    return "No numeric column pairs have enough variation to compute a correlation."


def _categories_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    categorical = ctx["categorical"]
    category = ctx["category"]
    if category not in categorical and categorical:
        category = next(iter(categorical))
    stats = categorical.get(category) or {}
    if stats.get("top") is not None:
        return (
            f"{_cap(_plain_name(category))} has {_to_int(stats.get('distinct'), 0):,} distinct "
            f"values; {stats.get('top')} is the most common "
            f"({_to_int(stats.get('top_count'), 0):,} rows, {_pct(stats.get('top_pct'))} of rows)."
        )
    return _fallback_headline(
        ctx, insights, ("most common", "distinct", "categories"), "Categories"
    )


def _outliers_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    outlier = _outlier_bits(ctx)
    if outlier:
        col, count, pct = outlier
        if count > 0:
            return (
                f"{_cap(_plain_name(col))} has {count:,} outlier {_plural(count, 'value')} "
                f"({_pct(pct)} of rows) beyond 1.5x IQR."
            )
        return "No outlier values were detected beyond 1.5x IQR."
    if not ctx["numeric"]:
        leads = _leads_sentence(ctx)
        if leads:
            return f"No numeric columns are available for outlier detection; {leads}."
    return _fallback_headline(ctx, insights, ("outlier",), "Outliers")


def _quality_headline(ctx: dict[str, Any], insights: list[str]) -> str:
    if not ctx["has_quality_stats"]:
        return _fallback_headline(
            ctx, insights, ("missing", "duplicate", "data quality", "clean"), "Data quality"
        )
    missing = ctx["missing_cells"]
    duplicates = ctx["duplicate_rows"]
    if missing == 0 and duplicates == 0:
        head = "No missing values or duplicate rows remain after cleaning"
    else:
        parts = []
        if missing:
            parts.append(f"{missing:,} missing cells ({_pct(ctx['missing_pct'])})")
        if duplicates:
            parts.append(f"{duplicates:,} duplicate rows")
        head = "Data quality: " + " and ".join(parts) + " remain after cleaning"
    removed = ctx["rows_removed"]
    actions = ctx["cleaning_actions"]
    if removed > 0:
        tail = (
            f"; cleaning removed {removed:,} {_plural(removed, 'row')} "
            f"({actions:,} logged {_plural(actions, 'action')})"
        )
    else:
        tail = "; no rows were removed by cleaning"
    return head + tail + "."


def _headline(dashboard_id: str, title: str, ctx: dict[str, Any], insights: list[str]) -> str:
    kind = (DASHBOARD_SPECS.get(dashboard_id) or {}).get("headline") or ""
    if kind == "executive":
        return _executive_headline(ctx, insights)
    if kind == "revenue_growth":
        if ctx["trend"]:
            return _trend_sentence(ctx["trend"])
        measure = ctx["measure"]
        stats = ctx["numeric"].get(measure) or {}
        if measure and _to_float(stats.get("sum")) is not None:
            return (
                f"No dated trend was detected; total {_plain_name(measure)} is "
                f"{_fmt(stats.get('sum'))} across {ctx['rows']:,} rows."
            )
        leads = _leads_sentence(ctx)
        if leads:
            return f"No numeric measure or date column is available for period growth; {leads}."
        return _fallback_headline(ctx, insights, ("trend", "rose", "fell", "half"), title)
    if kind == "performance":
        return _performance_headline(ctx, insights)
    if kind == "trends":
        return _trends_headline(ctx, insights)
    if kind == "distributions":
        return _distribution_headline(ctx, insights)
    if kind == "correlations":
        return _correlation_headline(ctx, insights)
    if kind == "categories":
        return _categories_headline(ctx, insights)
    if kind == "outliers":
        return _outliers_headline(ctx, insights)
    if kind == "quality":
        return _quality_headline(ctx, insights)
    return _fallback_headline(ctx, insights, (), title)


def _chip_pool(ctx: dict[str, Any]) -> dict[str, dict[str, str]]:
    pool: dict[str, dict[str, str]] = {}
    if ctx["rows"] == 0:
        pool["empty"] = {"label": "empty dataset", "severity": "attention"}
        return pool
    if ctx["has_quality_stats"]:
        missing = ctx["missing_cells"]
        pool["missing"] = {
            "label": "0 missing" if missing == 0 else f"{missing:,} missing",
            "severity": "ok" if missing == 0 else "attention",
        }
        duplicates = ctx["duplicate_rows"]
        pool["duplicates"] = {
            "label": "0 duplicates" if duplicates == 0 else f"{duplicates:,} duplicates",
            "severity": "ok" if duplicates == 0 else "attention",
        }
    if ctx["numeric"]:
        outlier = _outlier_bits(ctx)
        count = outlier[1] if outlier else 0
        pool["outliers"] = {
            "label": "no outliers" if count == 0 else f"{count:,} {_plural(count, 'outlier')}",
            "severity": "ok" if count == 0 else "attention",
        }
    bits = _group_bits(ctx["group_summary"])
    if bits:
        group, _value, share = bits
        if share is not None and share >= 25:
            pool["concentration"] = {"label": f"{group} dominates", "severity": "info"}
        else:
            suffix = f" ({_pct(share)}%)" if share is not None else ""
            pool["concentration"] = {"label": f"{group} leads{suffix}", "severity": "info"}
    trend = ctx["trend"]
    if trend:
        change = _to_float(trend.get("change_pct"))
        if change is not None:
            if change == 0:
                pool["trend"] = {"label": "flat trend", "severity": "info"}
            elif change > 0:
                pool["trend"] = {"label": f"grew {_pct(change)}", "severity": "info"}
            else:
                pool["trend"] = {"label": f"fell {_pct(abs(change))}", "severity": "info"}
    correlations = ctx["correlations"]
    if correlations:
        r = _to_float(correlations[0].get("r"))
        if r is not None:
            strength_abs = abs(r)
            strength = (
                "strong" if strength_abs >= 0.7 else ("moderate" if strength_abs >= 0.4 else "weak")
            )
            pool["correlation"] = {"label": f"{strength} correlation {r:.2f}", "severity": "info"}
    if ctx["rows_removed"] > 0:
        pool["rows_removed"] = {
            "label": f"{ctx['rows_removed']:,} rows removed",
            "severity": "info",
        }
    return pool


def _status_chips(dashboard_id: str, ctx: dict[str, Any]) -> list[dict[str, str]]:
    pool = _chip_pool(ctx)
    order = (DASHBOARD_SPECS.get(dashboard_id) or {}).get("chip_order") or ()
    chips: list[dict[str, str]] = []
    seen: set[str] = set()
    for key in order:
        chip = pool.get(key)
        if not chip or chip["label"] in seen:
            continue
        chips.append({"label": chip["label"], "severity": chip["severity"]})
        seen.add(chip["label"])
        if len(chips) >= 3:
            break
    if not chips:
        if pool.get("empty"):
            chips.append(dict(pool["empty"]))
        elif ctx["rows"] > 0:
            chips.append({"label": f"{ctx['rows']:,} rows", "severity": "info"})
    return chips


def _classify_kpi_label(label: str, top_seen: int) -> str:
    low = label.strip().lower()
    if low in _DIAGNOSTIC_LABELS:
        return {
            "rows": "rows",
            "columns": "columns",
            "duplicate rows": "duplicate_rows",
            "missing cells": "missing_cells",
        }[low]
    if low == "date range":
        return "date_range"
    if low == "period growth":
        return "growth"
    if low == "outliers":
        return "outliers"
    if low.startswith("total "):
        return "total"
    if low.startswith("average "):
        return "average"
    if low.startswith("top "):
        return "top_primary" if top_seen == 0 else "top_secondary"
    return "other"


def _kpi_labels(dashboard_id: str, key_values: list[dict[str, Any]]) -> list[str]:
    labels = [
        item["label"]
        for item in key_values
        if isinstance(item.get("label"), str) and item["label"].strip()
    ]
    wanted = list((DASHBOARD_SPECS.get(dashboard_id) or {}).get("kpi_kinds") or ())
    kinds: list[tuple[str, str]] = []
    top_seen = 0
    for label in labels:
        kind = _classify_kpi_label(label, top_seen)
        if kind == "top_primary":
            top_seen += 1
        kinds.append((label, kind))
    selected = [label for label, kind in kinds if kind in wanted]
    spec_headline = (DASHBOARD_SPECS.get(dashboard_id) or {}).get("headline")
    if not selected:
        if spec_headline == "quality":
            selected = [label for label, kind in kinds if kind in _DIAGNOSTIC_KINDS]
        else:
            selected = [
                label for label, kind in kinds if kind not in _DIAGNOSTIC_KINDS and kind != "other"
            ] or [label for label, _kind in kinds]
    elif len(selected) < 2 and spec_headline != "quality":
        extras = [
            label
            for label, kind in kinds
            if label not in selected and kind not in _DIAGNOSTIC_KINDS and kind != "other"
        ]
        selected = selected + extras
    return selected[:4]


def enrich_dashboards(
    dashboards: list[dict[str, Any]],
    record: Any,
    key_values: list[dict[str, Any]],
    rows_removed: int,
) -> list[dict[str, Any]]:
    """Add ``headline``, ``status_chips`` and ``kpi_labels`` to each dashboard."""
    labels = [
        str(item.get("label"))
        for item in key_values
        if isinstance(item.get("label"), str) and item["label"].strip()
    ]
    ctx = _context(record, labels, rows_removed)
    insights = [str(text) for text in (getattr(record.analysis, "insights", None) or [])]
    enriched: list[dict[str, Any]] = []
    for dashboard in dashboards:
        if not isinstance(dashboard, dict):
            continue
        dashboard_id = str(dashboard.get("id") or "")
        title = str(dashboard.get("title") or "Dashboard")
        entry = dict(dashboard)
        entry["headline"] = _headline(dashboard_id, title, ctx, insights)
        entry["status_chips"] = _status_chips(dashboard_id, ctx)
        entry["kpi_labels"] = _kpi_labels(dashboard_id, key_values)
        enriched.append(entry)
    return enriched
