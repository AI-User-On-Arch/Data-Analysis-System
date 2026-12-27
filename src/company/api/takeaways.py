"""Deterministic one-sentence takeaways for each chart in the payload."""

from __future__ import annotations

import math
import re
from typing import Any

import pandas as pd

from company.api.chart_meta import (
    SECTION_CATEGORIES,
    SECTION_DISTRIBUTION,
    SECTION_OUTLIERS,
    SECTION_OVERVIEW,
    SECTION_RELATIONSHIPS,
    SECTION_TOP_CONTRIBUTORS,
    SECTION_TREND,
    section_for_topic,
)
from company.api.serialization import to_jsonable

_MONEY_HINTS = (
    "revenue",
    "price",
    "sales",
    "cost",
    "amount",
    "profit",
    "discount",
    "margin",
    "budget",
    "spend",
    "fee",
)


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


def _fmt(value: Any, column: str = "") -> str:
    number = _to_float(value)
    if number is None:
        return "n/a"
    lower = str(column or "").lower()
    money = any(hint in lower for hint in _MONEY_HINTS)
    if money:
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
    text = f"{abs(number):.1f}".rstrip("0").rstrip(".")
    return f"{text}%"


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


def _col_label(column: Any) -> str:
    text = re.sub(r"[_\-]+", " ", str(column or "")).strip()
    return " ".join(
        word.upper() if word.lower() in _ACRONYM_WORDS else word for word in text.split()
    )


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


def _field(spec: Any, name: str, default: Any = None) -> Any:
    if isinstance(spec, dict):
        return spec.get(name, default)
    return getattr(spec, name, default)


def _axis_title(layout: dict[str, Any], axis: str) -> str:
    node = layout.get(f"{axis}axis")
    if not isinstance(node, dict):
        return ""
    title = node.get("title")
    if isinstance(title, dict):
        return str(title.get("text") or "").strip()
    return str(title or "").strip()


def _clean_y_label(text: str) -> str:
    cleaned = re.sub(r"^(sum|average|mean|count) of\s+", "", text.strip(), flags=re.I)
    return cleaned.strip()


def _period_label(value: Any) -> str:
    text = str(value)
    if re.fullmatch(r"\d{4}-\d{2}", text):
        try:
            ts = pd.Timestamp(text + "-01")
            return f"{ts.strftime('%b')} {ts.year}"
        except (TypeError, ValueError):
            return text
    if re.match(r"^\d{4}-\d{2}-\d{2}", text):
        try:
            ts = pd.Timestamp(text)
            return f"{ts.strftime('%b')} {ts.day}, {ts.year}"
        except (TypeError, ValueError):
            return text
    return text


def _traces(figure: Any) -> list[dict[str, Any]]:
    if not isinstance(figure, dict):
        return []
    data = figure.get("data")
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def _layout(figure: Any) -> dict[str, Any]:
    if not isinstance(figure, dict):
        return {}
    layout = figure.get("layout")
    return layout if isinstance(layout, dict) else {}


def _kind(spec: Any, traces: list[dict[str, Any]], title: str) -> str:
    kind = str(_field(spec, "kind") or "").strip().lower()
    if kind:
        return kind
    if traces:
        trace = traces[0]
        ttype = str(trace.get("type") or "").lower()
        mode = str(trace.get("mode") or "").lower()
        if ttype == "scatter":
            return "line" if "lines" in mode else "scatter"
        if ttype in {"histogram", "bar", "box", "heatmap"}:
            return ttype
    lower = title.lower()
    if "heatmap" in lower:
        return "heatmap"
    if "histogram" in lower:
        return "histogram"
    return ""


def _numeric_stats(
    record: Any,
    column: str,
    fallback_values: list[float] | None = None,
) -> dict[str, Any] | None:
    stats = getattr(getattr(record, "analysis", None), "summary_stats", None)
    stats = stats if isinstance(stats, dict) else {}
    numeric = stats.get("numeric") if isinstance(stats.get("numeric"), dict) else {}
    item = numeric.get(column) if isinstance(numeric, dict) else None
    result: dict[str, Any] = {}
    if isinstance(item, dict) and int(_to_float(item.get("count")) or 0) > 0:
        result = {
            "count": int(_to_float(item.get("count")) or 0),
            "mean": _to_float(item.get("mean")),
            "median": _to_float(item.get("median")),
            "min": _to_float(item.get("min")),
            "max": _to_float(item.get("max")),
            "q25": _to_float(item.get("q25")),
            "q75": _to_float(item.get("q75")),
            "outliers": int(_to_float(item.get("outliers")) or 0),
            "outlier_pct": _to_float(item.get("outlier_pct")) or 0.0,
        }
        if None not in (result["q25"], result["q75"]):
            return result

    series = None
    frame = getattr(record, "clean_frame", None)
    if frame is not None and column in getattr(frame, "columns", []):
        series = pd.to_numeric(frame[column], errors="coerce").dropna()
    elif fallback_values:
        series = pd.to_numeric(pd.Series(fallback_values), errors="coerce").dropna()
    if series is None or len(series) == 0:
        if result:
            return result
        return None
    count = int(len(series))
    q1 = float(series.quantile(0.25))
    q3 = float(series.quantile(0.75))
    iqr = q3 - q1
    if iqr > 0:
        outliers = int(((series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)).sum())
    else:
        outliers = 0
    computed = {
        "count": count,
        "mean": float(series.mean()),
        "median": float(series.median()),
        "min": float(series.min()),
        "max": float(series.max()),
        "q25": q1,
        "q75": q3,
        "outliers": outliers,
        "outlier_pct": round(outliers / count * 100.0, 2) if count else 0.0,
    }
    if not result:
        return computed
    for key, value in computed.items():
        if result.get(key) is None:
            result[key] = value
    return result


def _rows(record: Any) -> int:
    stats = getattr(getattr(record, "analysis", None), "summary_stats", None)
    if isinstance(stats, dict) and _to_float(stats.get("rows")) is not None:
        return int(_to_float(stats.get("rows")) or 0)
    frame = getattr(record, "clean_frame", None)
    return int(len(frame)) if frame is not None else 0


def _correlation_for(record: Any, spec: Any, x_column: str, y_column: str) -> float | None:
    params = _field(spec, "params") or {}
    if isinstance(params, dict):
        direct = _to_float(params.get("correlation"))
        if direct is not None:
            return direct
    stats = getattr(getattr(record, "analysis", None), "summary_stats", None)
    correlations = stats.get("correlations") if isinstance(stats, dict) else None
    wanted = {x_column, y_column}
    if isinstance(correlations, list):
        for pair in correlations:
            if not isinstance(pair, dict):
                continue
            if {str(pair.get("x")), str(pair.get("y"))} == wanted:
                value = _to_float(pair.get("r"))
                if value is not None:
                    return value
    return None


def _compute_correlation(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 3:
        return None
    sx = pd.Series(xs, dtype=float)
    sy = pd.Series(ys, dtype=float)
    if sx.nunique() < 2 or sy.nunique() < 2:
        return None
    r = _to_float(sx.corr(sy))
    return r


# ---------------------------------------------------------------------------
# per-kind takeaways


def _period_word(values: list[Any]) -> str:
    labels = [str(value) for value in values]
    if labels and all(re.fullmatch(r"\d{4}-\d{2}", label) for label in labels):
        return "Monthly"
    if labels and all(re.match(r"^\d{4}-\d{2}-\d{2}", label) for label in labels):
        return "Daily"
    return ""


def _period_change_takeaway(
    pairs: list[tuple[Any, float | None]],
    measure: str,
    y_column: str,
    period_word: str,
) -> str | None:
    clean = [(x, y) for x, y in pairs if y is not None]
    if not clean:
        return None
    if len(clean) == 1:
        x, value = clean[0]
        return (
            f"Only one period is shown: {measure} is {_fmt(value, y_column)} in {_period_label(x)}."
        )
    first_x, first_y = clean[0]
    last_x, last_y = clean[-1]
    high_x, high_y = max(clean, key=lambda pair: pair[1] or 0)
    low_x, low_y = min(clean, key=lambda pair: pair[1] or 0)
    change = None
    if first_y not in (None, 0) and last_y is not None:
        change = (last_y - first_y) / abs(first_y) * 100.0
    if change is None:
        movement = (
            f"moved from {_fmt(first_y, y_column)} in {_period_label(first_x)} to "
            f"{_fmt(last_y, y_column)} in {_period_label(last_x)}"
        )
    elif abs(change) < 0.05:
        movement = (
            f"was flat at {_fmt(last_y, y_column)} between {_period_label(first_x)} and "
            f"{_period_label(last_x)}"
        )
    else:
        verb = "grew" if change > 0 else "fell"
        movement = (
            f"{verb} {_pct(change)} from {_fmt(first_y, y_column)} in {_period_label(first_x)} "
            f"to {_fmt(last_y, y_column)} in {_period_label(last_x)}"
        )
    sentence = f"{period_word} {measure} {movement}".strip()
    extras: list[str] = []
    if str(high_x) != str(last_x):
        extras.append(f"peak of {_fmt(high_y, y_column)} in {_period_label(high_x)}")
    if str(low_x) != str(first_x) and str(low_x) != str(last_x):
        extras.append(f"low of {_fmt(low_y, y_column)} in {_period_label(low_x)}")
    if extras:
        sentence += ", with a " + " and a ".join(extras)
    return sentence + "."


def _composition_takeaway(traces: list[dict[str, Any]], spec: Any) -> str | None:
    x_label = _col_label(_field(spec, "x") or "category")
    group_label = _col_label(_field(spec, "group_by") or "group")
    y_column = _field(spec, "y")
    aggregation = str(_field(spec, "aggregation") or "count").lower()
    best: tuple[float, str, str] | None = None
    for trace in traces:
        xs = list(trace.get("x") or [])
        ys = list(trace.get("y") or [])
        group_name = str(trace.get("name") or "")
        for x, y in zip(xs, ys):
            value = _to_float(y)
            if value is None:
                continue
            if best is None or value > best[0]:
                best = (value, str(x), group_name)
    if best is None:
        return None
    value, x_value, group_name = best
    if not y_column or aggregation == "count":
        count = int(round(value))
        noun = "record" if count == 1 else "records"
        return (
            f"{x_value} / {group_name} is the most common {x_label}–{group_label} "
            f"pair ({count:,} {noun})."
        )
    measure = _col_label(y_column)
    return (
        f"{x_value} / {group_name} is the largest {x_label}–{group_label} cell "
        f"({_fmt(value, y_column)} {measure})."
    )


def _bar_takeaway(
    trace: dict[str, Any], spec: Any, record: Any, layout: dict[str, Any]
) -> str | None:
    xs = list(trace.get("x") or [])
    ys = list(trace.get("y") or [])
    if not xs or not ys:
        return None
    pairs = [(str(x), _to_float(y)) for x, y in zip(xs, ys) if _to_float(y) is not None]
    if not pairs:
        return None
    category_raw = _field(spec, "x") or _clean_y_label(_axis_title(layout, "x")) or "category"
    category = _col_label(category_raw)
    y_axis_raw = _axis_title(layout, "y")
    aggregation = _field(spec, "aggregation")
    if aggregation is None and y_axis_raw:
        axis_low = y_axis_raw.strip().lower()
        if axis_low.startswith("sum of"):
            aggregation = "sum"
        elif axis_low.startswith(("average of", "mean of")):
            aggregation = "mean"
        elif axis_low == "count":
            aggregation = "count"
    y_column = _field(spec, "y")
    if not y_column and y_axis_raw and str(aggregation or "").lower() != "count":
        y_column = _clean_y_label(y_axis_raw) or None
    period_word = _period_word([pair[0] for pair in pairs])
    if period_word:
        if not y_column or str(aggregation or "").lower() == "count":
            measure = "record count"
            y_col = ""
        else:
            measure = _col_label(y_column)
            if measure.lower() == "count":
                measure = "record count"
            y_col = str(y_column)
        period_text = _period_change_takeaway(pairs, measure, y_col, period_word)
        if period_text:
            return period_text
    ordered = sorted(pairs, key=lambda pair: pair[1], reverse=True)
    top_x, top_v = ordered[0]
    low_x, low_v = ordered[-1]

    if not y_column or str(aggregation or "").lower() == "count":
        top_count = int(round(top_v or 0))
        total = _rows(record) or int(round(sum(value or 0 for _, value in pairs)))
        share = (top_count / total * 100.0) if total else None
        noun = "record" if top_count == 1 else "records"
        text = f"{top_x} is the most common {category} ({top_count:,} {noun}"
        if share is not None:
            text += f", {_pct(share)} of rows"
        text += ")"
        if top_x != low_x or len(ordered) > 1:
            text += f", ahead of {ordered[1][0]} ({int(round(ordered[1][1] or 0)):,})."
        else:
            text += "."
        return text

    measure = _col_label(y_column)
    agg_word = {"sum": "total", "mean": "average"}.get(str(aggregation or "").lower(), "")
    prefix = f"{agg_word} " if agg_word else ""
    if top_x == low_x:
        return (
            f"{top_x} is the only {category} shown, at {_fmt(top_v, y_column)} {prefix}{measure}."
        )
    return (
        f"{top_x} leads with {_fmt(top_v, y_column)} {prefix}{measure}; "
        f"{low_x} is lowest at {_fmt(low_v, y_column)}."
    )


def _trend_line_takeaway(
    pairs: list[tuple[str, float]],
    measure: str,
    y_column: str,
    period_word: str,
) -> str | None:
    """Describe a trend line by its peak/trough and where it ends (not start-to-end growth)."""
    if not pairs:
        return None
    if len(pairs) == 1:
        x, value = pairs[0]
        return (
            f"Only one point is shown: {measure} is {_fmt(value, y_column)} in {_period_label(x)}."
        )
    first_x, first_y = pairs[0]
    last_x, last_y = pairs[-1]
    high_x, high_y = max(pairs, key=lambda pair: pair[1])
    low_x, low_y = min(pairs, key=lambda pair: pair[1])
    subject = f"{period_word} {measure}".strip()
    if high_y == low_y:
        return (
            f"{subject} stayed flat at {_fmt(high_y, y_column)} between "
            f"{_period_label(first_x)} and {_period_label(last_x)}."
        )
    lead = (
        f"{subject} peaks in {_period_label(high_x)} at {_fmt(high_y, y_column)} "
        f"and bottoms in {_period_label(low_x)} at {_fmt(low_y, y_column)}"
    )
    change = None
    if first_y not in (None, 0) and last_y is not None:
        change = (last_y - first_y) / abs(first_y) * 100.0
    if change is None or abs(change) < 0.05:
        tail = f", ending near its {_period_label(first_x)} level in {_period_label(last_x)}"
    elif high_x == last_x:
        tail = f", ending at its high in {_period_label(last_x)}"
    else:
        direction = "above" if change > 0 else "below"
        tail = (
            f", ending {_pct(change)} {direction} its {_period_label(first_x)} "
            f"level in {_period_label(last_x)}"
        )
    return f"{lead}{tail}."


def _line_takeaway(trace: dict[str, Any], spec: Any, layout: dict[str, Any]) -> str | None:
    xs = list(trace.get("x") or [])
    ys = list(trace.get("y") or [])
    pairs = [(str(x), _to_float(y)) for x, y in zip(xs, ys) if _to_float(y) is not None]
    if not pairs:
        return None
    y_column = _field(spec, "y") or _clean_y_label(_axis_title(layout, "y")) or trace.get("name")
    measure = _col_label(y_column or "value")
    if measure.lower() == "count":
        measure = "record count"
    x_axis = _axis_title(layout, "x").lower()
    period_word = _period_word([x for x, _ in pairs])
    if not period_word and ("month" in x_axis or "day" in x_axis or "date" in x_axis):
        period_word = "Monthly" if "month" in x_axis else "Daily"
    return _trend_line_takeaway(pairs, measure, str(y_column or ""), period_word)


def _histogram_takeaway(
    trace: dict[str, Any], spec: Any, record: Any, layout: dict[str, Any]
) -> str | None:
    column = _field(spec, "x") or _clean_y_label(_axis_title(layout, "x")) or trace.get("name")
    raw_values = [_to_float(v) for v in (trace.get("x") or [])]
    values = [v for v in raw_values if v is not None]
    stats = _numeric_stats(record, str(column or ""), values)
    if not stats or not stats.get("count"):
        return None
    count = int(stats.get("count") or 0)
    label = _cap(_col_label(column or "value"))
    if count == 1:
        value = stats.get("mean")
        return f"{label} has a single value of {_fmt(value, str(column or ''))}."
    mean_v = stats.get("mean")
    median_v = stats.get("median")
    min_v = stats.get("min")
    max_v = stats.get("max")
    q25 = stats.get("q25")
    q75 = stats.get("q75")
    if None in (mean_v, median_v, min_v, max_v, q25, q75):
        return None
    col = str(column or "")
    if abs(median_v) > 1e-9 and mean_v > median_v * 1.15:
        return (
            f"{label} is right-skewed: three in four records sit under {_fmt(q75, col)}, "
            f"with a few large values up to {_fmt(max_v, col)}."
        )
    if abs(median_v) > 1e-9 and mean_v < median_v * 0.85:
        return (
            f"{label} is left-skewed: three in four records sit above {_fmt(q25, col)}, "
            f"with a few low values down to {_fmt(min_v, col)}."
        )
    return (
        f"{label} is fairly symmetric: most records sit between {_fmt(q25, col)} and "
        f"{_fmt(q75, col)}, centered on a median of {_fmt(median_v, col)}."
    )


def _scatter_takeaway(
    trace: dict[str, Any], spec: Any, record: Any, layout: dict[str, Any]
) -> str | None:
    x_column = _field(spec, "x") or _clean_y_label(_axis_title(layout, "x")) or "x"
    y_column = _field(spec, "y") or _clean_y_label(_axis_title(layout, "y")) or "y"
    xl = _col_label(x_column)
    yl = _col_label(y_column)
    raw_x = [_to_float(v) for v in (trace.get("x") or [])]
    raw_y = [_to_float(v) for v in (trace.get("y") or [])]
    xs = [v for v in raw_x if v is not None]
    ys = [v for v in raw_y if v is not None]
    r = _correlation_for(record, spec, str(x_column), str(y_column))
    if r is None and len(xs) == len(ys) and xs:
        r = _compute_correlation(xs, ys)
    if r is not None:
        magnitude = abs(r)
        if magnitude >= 0.7:
            relation = "move together" if r > 0 else "move in opposite directions"
        elif magnitude >= 0.4:
            relation = (
                "show a moderate positive relationship"
                if r > 0
                else "show a moderate negative relationship"
            )
        else:
            relation = "show little relationship"
        return f"{_cap(yl)} and {xl} {relation} (r = {r:.2f})."
    if xs and ys:
        return (
            f"{_cap(yl)} vs {xl}: {min(len(xs), len(ys)):,} points, with {xl} ranging from "
            f"{_fmt(min(xs), x_column)} to {_fmt(max(xs), x_column)} and {yl} from "
            f"{_fmt(min(ys), y_column)} to {_fmt(max(ys), y_column)}."
        )
    return None


def _grouped_box_takeaway(
    traces: list[dict[str, Any]], spec: Any, layout: dict[str, Any]
) -> str | None:
    """Compare groups in a grouped box plot by median and spread (real trace values)."""
    y_column = _field(spec, "y") or _clean_y_label(_axis_title(layout, "y")) or "value"
    groups: list[tuple[str, float, float]] = []
    for trace in traces:
        values = [_to_float(v) for v in (trace.get("y") or [])]
        clean = [v for v in values if v is not None]
        if not clean:
            continue
        name = str(trace.get("name") or _field(spec, "x") or "group")
        series = pd.Series(clean, dtype=float)
        groups.append((name, float(series.median()), float(series.max() - series.min())))
    if len(groups) < 2:
        return None
    label = _col_label(y_column)
    if not label:
        return None
    high = max(groups, key=lambda item: item[1])
    low = min(groups, key=lambda item: item[1])
    wide = max(groups, key=lambda item: item[2])
    text = (
        f"{high[0]} has the highest median {label} ({_fmt(high[1], y_column)}), "
        f"while {low[0]} has the lowest ({_fmt(low[1], y_column)})"
    )
    if wide[0] in (high[0], low[0]):
        text += f"; {wide[0]} also has the widest range ({_fmt(wide[2], y_column)})"
    else:
        text += f"; {wide[0]} has the widest range ({_fmt(wide[2], y_column)})"
    return text + "."


def _box_takeaway(
    traces: list[dict[str, Any]], spec: Any, record: Any, layout: dict[str, Any]
) -> str | None:
    y_column = _field(spec, "y") or _clean_y_label(_axis_title(layout, "y")) or "value"
    combined: list[float] = []
    for trace in traces:
        for value in trace.get("y") or []:
            number = _to_float(value)
            if number is not None:
                combined.append(number)
    stats = _numeric_stats(record, str(y_column), combined)
    if not stats or not stats.get("count"):
        return None
    label = _cap(_col_label(y_column))
    outliers = int(stats.get("outliers") or 0)
    if outliers > 0:
        noun = "value" if outliers == 1 else "values"
        return (
            f"{label} has {outliers:,} outlier {noun} "
            f"({_pct(stats.get('outlier_pct'))} of rows) beyond 1.5x IQR."
        )
    return (
        f"{label} shows no outliers beyond 1.5x IQR "
        f"(values range from {_fmt(stats.get('min'), str(y_column))} to "
        f"{_fmt(stats.get('max'), str(y_column))})."
    )


def _heatmap_takeaway(trace: dict[str, Any], spec: Any, title: str) -> str | None:
    z = trace.get("z")
    xs = list(trace.get("x") or [])
    ys = list(trace.get("y") or [])
    params = _field(spec, "params") or {}
    is_corr = (
        (isinstance(params, dict) and str(params.get("mode") or "").lower() == "correlation")
        or "correlation" in title.lower()
        or "correlation" in str(trace.get("hovertemplate") or "").lower()
    )
    if isinstance(z, list) and z and isinstance(z[0], list):
        cells: dict[tuple[str, str], tuple[float, str, str]] = {}
        for i, row in enumerate(z):
            if not isinstance(row, list):
                continue
            for j, value in enumerate(row):
                if i == j:
                    continue
                number = _to_float(value)
                if number is None:
                    continue
                x_label = _col_label(xs[j]) if j < len(xs) else "x"
                y_label = _col_label(ys[i]) if i < len(ys) else "y"
                key = tuple(sorted((x_label.lower(), y_label.lower())))
                if key not in cells:
                    cells[key] = (number, _cap(y_label), x_label)
        if cells:
            if is_corr:
                items = list(cells.values())
                strong = max(items, key=lambda item: abs(item[0]))
                r, y_label, x_label = strong
                magnitude = abs(r)
                if magnitude >= 0.7:
                    strength = "strong positive" if r > 0 else "strong negative"
                elif magnitude >= 0.4:
                    strength = "moderate positive" if r > 0 else "moderate negative"
                else:
                    strength = "weak negative" if r < 0 else "weak positive"
                text = f"Strongest pair is {y_label} and {x_label} (r = {r:.2f}, {strength})"
                if len(items) > 1:
                    weak = min(items, key=lambda item: abs(item[0]))
                    wr, wy, wx = weak
                    text += f"; weakest is {wy} and {wx} (r = {wr:.2f})"
                return text + "."
            r, y_label, x_label = max(cells.values(), key=lambda item: item[0])
            return f"{y_label} and {_cap(x_label)} is the largest cell ({_fmt(r)})."
    return None


def _fallback(title: str, spec: Any, layout: dict[str, Any]) -> str:
    x_label = _col_label(_field(spec, "x") or _axis_title(layout, "x"))
    y_label = _col_label(_field(spec, "y") or _clean_y_label(_axis_title(layout, "y")))
    heading = title or "Chart"
    if x_label and y_label:
        return f"{heading}: {y_label} by {x_label}."
    if x_label:
        return f"{heading}: breakdown by {x_label}."
    if y_label:
        return f"{heading}: {y_label}."
    return f"{heading}."


def _quality_pairs(trace: dict[str, Any], spec: Any) -> list[tuple[str, float]]:
    labels = list(trace.get("x") or [])
    values = list(trace.get("y") or [])
    pairs = [
        (str(label), number)
        for label, value in zip(labels, values)
        if (number := _to_float(value)) is not None
    ]
    if pairs:
        return pairs
    params = _field(spec, "params") or {}
    items = params.get("items") if isinstance(params, dict) else None
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            number = _to_float(item.get("value"))
            if number is not None:
                pairs.append((str(item.get("label") or ""), number))
    return pairs


def _quality_takeaway(trace: dict[str, Any], spec: Any, record: Any, topic: str) -> str | None:
    pairs = _quality_pairs(trace, spec)
    if not pairs:
        return None
    top_label, top_value = max(pairs, key=lambda pair: pair[1])
    if topic == "quality_missing":
        params = _field(spec, "params") or {}
        raw_rows = _to_float(getattr(getattr(record, "profile", None), "row_count", None))
        if raw_rows is None and isinstance(params, dict):
            raw_rows = _to_float(params.get("raw_rows"))
        if top_value <= 0:
            if raw_rows is not None:
                return f"No missing values in any column across {int(round(raw_rows)):,} raw rows."
            return "No missing values in any column (0 missing cells)."
        affected = sum(1 for _label, value in pairs if value > 0)
        if raw_rows and raw_rows > 0:
            pct = top_value / raw_rows * 100.0
            text = (
                f"{_cap(top_label)} had the most missing values "
                f"({int(round(top_value)):,} of {int(round(raw_rows)):,} raw rows, {_pct(pct)})"
            )
        else:
            text = f"{_cap(top_label)} had the most missing values ({int(round(top_value)):,})"
        if affected > 1:
            text += f"; {affected:,} columns have missing values."
        else:
            text += "."
        return text
    if topic == "quality_distinct":
        low_label, low_value = min(pairs, key=lambda pair: pair[1])
        if top_value == low_value:
            return f"All {len(pairs):,} columns have {int(round(top_value)):,} distinct values."
        return (
            f"{_cap(top_label)} has the most distinct values ({int(round(top_value)):,}); "
            f"{_cap(low_label)} has the fewest ({int(round(low_value)):,})."
        )
    if topic == "quality_cleaning":
        total = sum(value for _label, value in pairs)
        noun = "rule" if len(pairs) == 1 else "rules"
        if total <= 0:
            return f"{len(pairs):,} cleaning {noun} logged, affecting 0 rows."
        return (
            f"{_cap(top_label)} affected the most rows ({int(round(top_value)):,} rows); "
            f"{len(pairs):,} cleaning {noun} applied."
        )
    return None


def _chart_takeaway(
    chart: dict[str, Any],
    spec: Any,
    record: Any,
) -> str:
    title = str(chart.get("title") or _field(spec, "title") or "Chart")
    figure = chart.get("figure")
    traces = _traces(figure)
    layout = _layout(figure)
    kind = _kind(spec, traces, title)
    primary = traces[0] if traces else {}
    params = _field(spec, "params") or {}
    topic = str(params.get("topic") or "").strip() if isinstance(params, dict) else ""
    title_low = title.lower()
    if not topic:
        if "missing values by column" in title_low:
            topic = "quality_missing"
        elif "distinct values by column" in title_low:
            topic = "quality_distinct"
        elif "rows affected by cleaning" in title_low or "cleaning rule" in title_low:
            topic = "quality_cleaning"
    text: str | None = None
    if topic in ("quality_missing", "quality_distinct", "quality_cleaning"):
        text = _quality_takeaway(primary, spec, record, topic)
    elif kind == "bar":
        if _field(spec, "group_by") and traces:
            text = _composition_takeaway(traces, spec)
            if not text:
                text = _bar_takeaway(primary, spec, record, layout)
        else:
            text = _bar_takeaway(primary, spec, record, layout)
    elif kind == "line":
        text = _line_takeaway(primary, spec, layout)
    elif kind == "histogram":
        text = _histogram_takeaway(primary, spec, record, layout)
    elif kind == "scatter":
        text = _scatter_takeaway(primary, spec, record, layout)
    elif kind == "box":
        if len(traces) > 1:
            text = _grouped_box_takeaway(traces, spec, layout)
        if not text:
            text = _box_takeaway(traces, spec, record, layout)
    elif kind == "heatmap":
        text = _heatmap_takeaway(primary, spec, title)
    if not text or not text.strip():
        text = _fallback(title, spec, layout)
    return text.strip()


def _question_label(value: Any) -> str:
    text = _col_label(value)
    return " ".join(
        word if (len(word) > 1 and word.isupper()) else word.lower() for word in text.split()
    )


def _plural_measure(measure_raw: str) -> bool:
    words = _question_label(measure_raw).split()
    if not words:
        return False
    last = words[-1]
    return len(last) > 1 and last.endswith("s") and not last.endswith(("ss", "us", "is"))


def _plain_axis_title(layout: dict[str, Any], axis: str) -> str:
    text = _axis_title(layout, axis)
    text = re.sub(r"\s*\((?:month|day)\)\s*$", "", text.strip(), flags=re.I)
    return _clean_y_label(text)


def _chart_measure_raw(
    hints: dict[str, Any], layout: dict[str, Any], traces: list[dict[str, Any]]
) -> str:
    y_column = str(hints.get("y") or "")
    if y_column:
        return _col_label(y_column)
    axis_y = _plain_axis_title(layout, "y")
    if axis_y and axis_y.lower() not in {"count", "frequency", "value"}:
        return _col_label(axis_y)
    x_column = str(hints.get("x") or "")
    if x_column:
        return _col_label(x_column)
    axis_x = _plain_axis_title(layout, "x")
    if axis_x:
        return _col_label(axis_x)
    for trace in traces:
        name = str(trace.get("name") or "").strip()
        if name and name.lower() not in {"count", "value"}:
            return _col_label(name)
    return ""


def _chart_category_raw(hints: dict[str, Any], layout: dict[str, Any]) -> str:
    x_column = str(hints.get("x") or "")
    if x_column:
        return _col_label(x_column)
    return _col_label(_plain_axis_title(layout, "x"))


def _chart_descriptors(chart: dict[str, Any], spec: Any) -> tuple[str, str]:
    """Return ``(question, section)`` for one chart (old records derive from spec/figure)."""
    from company.api.dashboards import chart_topic_and_hints

    topic, hints = chart_topic_and_hints(chart, spec)
    figure = chart.get("figure")
    layout = _layout(figure)
    traces = _traces(figure)
    kind = str(hints.get("kind") or "").lower()
    y_column = str(hints.get("y") or "")
    aggregation = str(hints.get("aggregation") or "").lower()
    measure_raw = _chart_measure_raw(hints, layout, traces)
    measure = _question_label(measure_raw) or "the measured value"
    category_raw = _chart_category_raw(hints, layout)
    category = _question_label(category_raw) or "group"
    measure_context = f"{y_column} {measure_raw}".lower()
    revenue_like = any(token in measure_context for token in ("revenue", "sales", "income"))
    plural = _plural_measure(measure_raw)

    if topic == "quality_missing":
        question = "Which columns have missing values?"
    elif topic == "quality_distinct":
        question = "How many distinct values does each column have?"
    elif topic == "quality_cleaning":
        question = "Which cleaning rules changed the most rows?"
    elif topic == "trend_primary":
        if aggregation == "mean":
            question = f"How is average {measure} trending over time?"
        elif plural:
            question = f"How are {measure} trending over time?"
        else:
            question = f"How is {measure} trending over time?"
    elif topic == "trend_count":
        question = "How does the record count change over time?"
    elif topic == "growth_period":
        if aggregation == "mean":
            question = f"How did average {measure} change period over period?"
        else:
            question = f"How much did {measure} grow period over period?"
    elif topic in ("group_primary", "group_secondary", "group_product"):
        if aggregation == "mean":
            question = f"Which {category} has the highest average {measure}?"
        elif revenue_like:
            question = f"Which {category} brings in the most {measure}?"
        else:
            question = f"Which {category} has the highest {measure}?"
    elif topic == "group_avg_primary":
        question = f"Which {category} has the highest average {measure}?"
    elif topic == "distribution":
        verb = "are" if plural else "is"
        question = f"How {verb} {measure} distributed across records?"
    elif topic == "box_primary_group":
        verb = "do" if plural else "does"
        question = f"How {verb} {measure} vary by {category}?"
    elif topic in ("box_primary", "box_secondary"):
        question = f"Where are the {measure} outliers?"
    elif topic == "correlation_heatmap":
        question = "Which measures move together?"
    elif topic in ("scatter_pair", "scatter_pair_2"):
        x_raw = str(hints.get("x") or "") or _plain_axis_title(layout, "x")
        y_raw = str(hints.get("y") or "") or _plain_axis_title(layout, "y")
        x_label = _question_label(x_raw) or "the first measure"
        y_label = _question_label(y_raw) or "the second measure"
        if x_label == y_label:
            question = "How closely do these measures move together?"
        else:
            question = f"How closely are {x_label} and {y_label} related?"
    elif topic == "category_counts":
        question = (
            f"Which {category} is most common?"
            if category_raw
            else "Which categories are most common?"
        )
    elif topic == "composition":
        group_label = _question_label(hints.get("group_by") or "")
        if group_label and group_label != category:
            question = f"How are records split across {category} and {group_label}?"
        else:
            question = f"How are records split across {category}?"
    elif kind == "line":
        if y_column or measure_raw:
            verb = "are" if plural else "is"
            question = f"How {verb} {measure} trending over time?"
        else:
            question = "How does the record count change over time?"
    elif kind == "histogram":
        verb = "are" if plural else "is"
        question = f"How {verb} {measure} distributed across records?"
    elif kind == "box":
        if hints.get("x") and hints.get("y"):
            verb = "do" if plural else "does"
            question = f"How {verb} {measure} vary by {category}?"
        else:
            question = f"Where are the {measure} outliers?"
    elif kind in ("scatter", "heatmap"):
        question = "Which measures move together?"
    elif kind == "bar":
        if (y_column or measure_raw) and aggregation != "count":
            question = f"Which {category} has the highest {measure}?"
        else:
            question = (
                f"Which {category} is most common?"
                if category_raw
                else "Which categories are most common?"
            )
    else:
        clean_title = _question_label(chart.get("title") or "")
        question = (
            f'What does "{clean_title}" show?' if clean_title else "What does this chart show?"
        )

    section = section_for_topic(topic, measure_raw)
    if section == SECTION_OVERVIEW:
        if kind == "line":
            section = SECTION_TREND
        elif kind == "histogram":
            section = SECTION_DISTRIBUTION
        elif kind == "box":
            section = SECTION_OUTLIERS
        elif kind in ("scatter", "heatmap"):
            section = SECTION_RELATIONSHIPS
        elif kind == "bar":
            if (y_column or measure_raw) and aggregation != "count":
                section = SECTION_TOP_CONTRIBUTORS
            else:
                section = SECTION_CATEGORIES
    return question, section


def enrich_charts(record: Any) -> list[dict[str, Any]]:
    """Build payload ``charts`` with ``takeaway``, ``question`` and ``section``."""
    specs_by_id: dict[str, Any] = {}
    for spec in getattr(getattr(record, "analysis", None), "chart_specs", None) or []:
        spec_id = _field(spec, "id")
        if spec_id is not None:
            specs_by_id[str(spec_id)] = spec
    result: list[dict[str, Any]] = []
    used_questions: set[str] = set()
    for chart in getattr(record, "charts", None) or []:
        if not isinstance(chart, dict):
            continue
        chart_id = to_jsonable(chart.get("id"))
        spec = specs_by_id.get(str(chart.get("id"))) if chart.get("id") is not None else None
        question, section = _chart_descriptors(chart, spec)
        if question in used_questions:
            title = _question_label(chart.get("title") or _field(spec, "title") or "")
            base = question.rstrip("?")
            candidate = f"{base} — {title}?" if title else ""
            if not candidate or candidate in used_questions:
                suffix = 2
                while f"{base} ({suffix})?" in used_questions:
                    suffix += 1
                candidate = f"{base} ({suffix})?"
            question = candidate
        used_questions.add(question)
        result.append(
            {
                "id": chart_id,
                "title": to_jsonable(chart.get("title")),
                "figure": to_jsonable(chart.get("figure")),
                "takeaway": _chart_takeaway(chart, spec, record),
                "question": question,
                "section": section,
            }
        )
    return result
