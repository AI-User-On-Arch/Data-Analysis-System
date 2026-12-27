"""Group generated charts into the fixed decision dashboards by topic."""

from __future__ import annotations

from typing import Any

from company.api.chart_meta import SECTION_OVERVIEW, section_for_topic, section_rank

# Frozen dashboard list: ids, sections, titles and order are part of the API contract.
DASHBOARD_DEFS: tuple[tuple[str, str, str, str], ...] = (
    (
        "ceo-executive-overview",
        "CEO",
        "Executive Overview",
        "Headline totals and the primary measure broken down by the main business dimension.",
    ),
    (
        "ceo-revenue-growth",
        "CEO",
        "Revenue & Growth",
        "How the primary measure trends and grows over time.",
    ),
    (
        "leaders-performance",
        "Leaders",
        "Region & Category Performance",
        "How regions and categories compare on the primary measure.",
    ),
    (
        "leaders-trends",
        "Leaders",
        "Trends and Anomalies",
        "Period-over-period trends and where values move unusually.",
    ),
    (
        "analyst-distributions",
        "Analyst/Scientist",
        "Distributions",
        "Spread and shape of the main numeric measures.",
    ),
    (
        "analyst-correlations",
        "Analyst/Scientist",
        "Correlations",
        "How numeric measures relate to one another and the correlation matrix.",
    ),
    (
        "analyst-categories",
        "Analyst/Scientist",
        "Categories",
        "Counts and composition of the main categorical columns.",
    ),
    (
        "analyst-outliers",
        "Analyst/Scientist",
        "Outliers",
        "Spread and outlier values of measures within categories.",
    ),
    (
        "analyst-data-quality",
        "Analyst/Scientist",
        "Data Quality",
        "Cleaning actions applied and the column-level data profile.",
    ),
)

# Explicit content per dashboard: which chart topics it shows (in order),
# fallbacks when those are missing, KPI key-value kinds to feature, the
# headline logic kind, and status-chip priority.
DASHBOARD_SPECS: dict[str, dict[str, Any]] = {
    "ceo-executive-overview": {
        "topics": ("trend_primary", "trend_count", "group_primary", "group_secondary"),
        "fallback_topics": ("composition", "category_counts", "growth_period", "distribution"),
        "min_charts": 3,
        "max_charts": 4,
        "kpi_kinds": ("total", "average", "date_range", "top_primary"),
        "headline": "executive",
        "chip_order": (
            "concentration",
            "trend",
            "missing",
            "duplicates",
            "outliers",
            "rows_removed",
        ),
    },
    "ceo-revenue-growth": {
        "topics": (
            "trend_primary",
            "trend_count",
            "growth_period",
            "group_product",
            "group_secondary",
            "group_primary",
        ),
        "fallback_topics": ("composition", "category_counts", "distribution"),
        "min_charts": 2,
        "max_charts": 3,
        "kpi_kinds": ("total", "average", "growth"),
        "headline": "revenue_growth",
        "chip_order": ("trend", "outliers", "concentration", "missing", "duplicates"),
    },
    "leaders-performance": {
        "topics": ("group_primary", "group_secondary", "group_avg_primary"),
        "fallback_topics": ("group_product", "composition", "category_counts", "trend_primary"),
        "min_charts": 2,
        "max_charts": 4,
        "kpi_kinds": ("top_primary", "top_secondary", "total", "average"),
        "headline": "performance",
        "chip_order": ("concentration", "outliers", "missing", "duplicates", "trend"),
    },
    "leaders-trends": {
        "topics": (
            "trend_primary",
            "trend_count",
            "box_primary_group",
            "box_primary",
            "scatter_pair",
            "growth_period",
        ),
        "fallback_topics": ("box_secondary", "scatter_pair_2", "composition", "category_counts"),
        "min_charts": 2,
        "max_charts": 4,
        "kpi_kinds": ("growth", "outliers"),
        "headline": "trends",
        "chip_order": ("trend", "outliers", "concentration", "missing", "duplicates"),
    },
    "analyst-distributions": {
        "topics": ("distribution", "box_primary", "box_primary_group", "box_secondary"),
        "fallback_topics": ("category_counts", "composition"),
        "min_charts": 3,
        "max_charts": 4,
        "kpi_kinds": ("total", "average"),
        "headline": "distributions",
        "chip_order": ("outliers", "missing", "duplicates", "trend"),
    },
    "analyst-correlations": {
        "topics": ("correlation_heatmap", "scatter_pair", "scatter_pair_2"),
        "fallback_topics": ("category_counts", "composition", "distribution"),
        "min_charts": 2,
        "max_charts": 3,
        "kpi_kinds": ("total", "average"),
        "headline": "correlations",
        "chip_order": ("correlation", "outliers", "missing", "duplicates"),
    },
    "analyst-categories": {
        "topics": ("category_counts", "composition"),
        "fallback_topics": ("group_primary", "distribution", "trend_primary"),
        "min_charts": 3,
        "max_charts": 4,
        "kpi_kinds": ("top_primary", "top_secondary", "rows"),
        "headline": "categories",
        "chip_order": ("concentration", "missing", "duplicates", "outliers"),
    },
    "analyst-outliers": {
        "topics": ("box_primary_group", "box_primary", "box_secondary", "scatter_pair"),
        "fallback_topics": ("distribution", "category_counts"),
        "min_charts": 2,
        "max_charts": 3,
        "kpi_kinds": ("outliers", "total", "average"),
        "headline": "outliers",
        "chip_order": ("outliers", "concentration", "missing", "duplicates"),
    },
    "analyst-data-quality": {
        "topics": ("quality_missing", "quality_distinct", "quality_cleaning"),
        "fallback_topics": (),
        "min_charts": 2,
        "max_charts": 3,
        "kpi_kinds": ("rows", "columns", "duplicate_rows", "missing_cells"),
        "headline": "quality",
        "chip_order": ("missing", "duplicates", "rows_removed", "outliers"),
    },
}

_DASHBOARD_IDS = tuple(item[0] for item in DASHBOARD_DEFS)
_DATA_QUALITY_ID = "analyst-data-quality"
_FALLBACK_ORDER = (
    "ceo-executive-overview",
    "analyst-categories",
    "leaders-trends",
    "analyst-outliers",
    "analyst-distributions",
    "analyst-correlations",
    "leaders-performance",
    "ceo-revenue-growth",
)
_GLOBAL_FALLBACK_TOPICS = (
    "group_primary",
    "trend_primary",
    "category_counts",
    "composition",
    "distribution",
    "box_primary",
    "correlation_heatmap",
    "growth_period",
    "group_secondary",
)
_PERFORMANCE_HINTS = (
    "region",
    "category",
    "product",
    "segment",
    "channel",
    "market",
    "group",
    "performance",
)
# "See your level and below": which dashboard sections each role may see.
ROLE_SECTIONS: dict[str, tuple[str, ...]] = {
    "ceo": ("CEO", "Leaders", "Analyst/Scientist"),
    "leader": ("Leaders", "Analyst/Scientist"),
    "data_analyst": ("Analyst/Scientist",),
}


def dashboards_for_role(dashboards: list[dict[str, Any]], role: str) -> list[dict[str, Any]]:
    """Filter dashboards to the sections the account role is allowed to see."""
    allowed = ROLE_SECTIONS.get(role)
    if allowed is None:
        return list(dashboards)
    return [item for item in dashboards if item.get("section") in allowed]


def _field(spec: Any, name: str, default: Any = None) -> Any:
    if isinstance(spec, dict):
        return spec.get(name, default)
    return getattr(spec, name, default)


def _chart_hints(chart: dict[str, Any], spec: Any) -> dict[str, Any]:
    """Describe one chart from its ChartSpec, falling back to the figure JSON."""
    title = str(chart.get("title") or _field(spec, "title") or "")
    kind = _field(spec, "kind")
    x = _field(spec, "x")
    y = _field(spec, "y")
    aggregation = _field(spec, "aggregation")
    group_by = _field(spec, "group_by")
    params = _field(spec, "params") or {}
    if not isinstance(params, dict):
        params = {}

    if not kind:
        figure = chart.get("figure") or {}
        data = figure.get("data") if isinstance(figure, dict) else None
        trace = data[0] if isinstance(data, list) and data else {}
        trace_type = str(trace.get("type") or "").lower()
        mode = str(trace.get("mode") or "").lower()
        if trace_type == "scatter":
            kind = "line" if "lines" in mode else "scatter"
        elif trace_type in {"histogram", "bar", "box", "heatmap"}:
            kind = trace_type
        if not kind and "heatmap" in title.lower():
            kind = "heatmap"
        elif not kind and "histogram" in title.lower():
            kind = "histogram"

    return {
        "kind": str(kind or "").lower(),
        "x": str(x or ""),
        "y": str(y or ""),
        "aggregation": aggregation,
        "group_by": str(group_by or ""),
        "params": params,
        "title": title,
    }


def _candidate_dashboards(hints: dict[str, Any]) -> list[str]:
    kind = hints["kind"]
    if kind == "line":
        return ["ceo-revenue-growth", "leaders-trends"]
    if kind == "bar":
        if hints["y"] == "" or hints["aggregation"] == "count":
            return ["analyst-categories", "ceo-executive-overview"]
        candidates = ["ceo-executive-overview"]
        context = f"{hints['x']} {hints['title']} {hints['group_by']}".lower()
        if any(token in context for token in _PERFORMANCE_HINTS):
            candidates.append("leaders-performance")
        return candidates
    if kind == "histogram":
        return ["analyst-distributions"]
    if kind == "scatter":
        return ["analyst-correlations"]
    if kind == "box":
        return ["analyst-outliers"]
    if kind == "heatmap":
        mode = str(hints["params"].get("mode") or "").lower()
        columns = hints["params"].get("columns")
        if mode == "correlation" or columns is not None or "correlation" in hints["title"].lower():
            return ["analyst-correlations"]
        return ["analyst-categories"]
    return ["ceo-executive-overview"]


def _topic_for_chart(chart: dict[str, Any], spec: Any, hints: dict[str, Any]) -> str:
    """Topic for a rendered chart: explicit spec topic, else inferred (old records)."""
    topic = hints["params"].get("topic")
    if isinstance(topic, str) and topic.strip():
        return topic.strip()
    kind = hints["kind"]
    x = str(hints["x"] or "")
    y = str(hints["y"] or "")
    title = str(hints["title"] or "").lower()
    aggregation = hints.get("aggregation")
    group_by = hints["group_by"]
    if "missing values by column" in title:
        return "quality_missing"
    if "distinct values by column" in title:
        return "quality_distinct"
    if "rows affected by cleaning" in title or "cleaning rule" in title:
        return "quality_cleaning"
    if kind == "line":
        return "trend_primary" if y else "trend_count"
    if kind == "bar":
        if group_by:
            return "composition"
        if not y or aggregation == "count":
            return "category_counts"
        if aggregation == "mean":
            return "group_avg_primary"
        x_low = x.lower()
        if any(hint in x_low for hint in ("product", "item", "sku", "service")):
            return "group_product"
        if any(hint in x_low for hint in ("region", "market", "segment", "country", "city")):
            return "group_primary"
        if " by region" in title:
            return "group_primary"
        return "group_secondary"
    if kind == "histogram":
        return "distribution"
    if kind == "scatter":
        return "scatter_pair"
    if kind == "box":
        return "box_primary_group" if (x and y) else "box_primary"
    if kind == "heatmap":
        mode = str(hints["params"].get("mode") or "").lower()
        if mode == "crosstab" or (x and y and mode != "correlation"):
            return "composition"
        return "correlation_heatmap"
    return "other"


def chart_topic_and_hints(chart: dict[str, Any], spec: Any) -> tuple[str, dict[str, Any]]:
    """Resolve a chart's topic and raw hints (works for old records without topics)."""
    hints = _chart_hints(chart, spec)
    return _topic_for_chart(chart, spec, hints), hints


def _topic_target_dashboard(topic: str) -> str:
    if topic in ("distribution", "box_primary", "box_primary_group", "box_secondary"):
        return "analyst-distributions"
    if topic in ("correlation_heatmap", "scatter_pair", "scatter_pair_2"):
        return "analyst-correlations"
    if topic in ("trend_primary", "trend_count", "growth_period"):
        return "leaders-trends"
    if topic in ("category_counts", "composition"):
        return "analyst-categories"
    if topic in ("quality_missing", "quality_distinct", "quality_cleaning"):
        return _DATA_QUALITY_ID
    return "analyst-categories"


def build_dashboards(
    charts: list[dict[str, Any]],
    chart_specs: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """Assign charts to fixed dashboards by topic (inferred for old records)."""
    specs_by_id: dict[str, Any] = {}
    for spec in chart_specs or []:
        spec_id = _field(spec, "id")
        if spec_id is not None:
            specs_by_id[str(spec_id)] = spec

    ordered_ids: list[str] = []
    topic_by_id: dict[str, str] = {}
    section_by_id: dict[str, str] = {}
    for chart in charts:
        if not isinstance(chart, dict) or chart.get("id") is None:
            continue
        chart_id = str(chart["id"])
        ordered_ids.append(chart_id)
        spec = specs_by_id.get(chart_id)
        topic, hints = chart_topic_and_hints(chart, spec)
        topic_by_id[chart_id] = topic
        explicit_section = chart.get("section")
        if isinstance(explicit_section, str) and explicit_section.strip():
            section_by_id[chart_id] = explicit_section.strip()
        else:
            section_by_id[chart_id] = section_for_topic(topic, str(hints.get("y") or ""))

    topic_index: dict[str, list[str]] = {}
    for chart_id in ordered_ids:
        topic_index.setdefault(topic_by_id[chart_id], []).append(chart_id)

    buckets: dict[str, list[str]] = {dashboard_id: [] for dashboard_id in _DASHBOARD_IDS}
    for dashboard_id, _section, _title, _description in DASHBOARD_DEFS:
        spec_def = DASHBOARD_SPECS.get(dashboard_id, {})
        max_charts = int(spec_def.get("max_charts", 4))
        if max_charts <= 0:
            continue
        min_charts = int(spec_def.get("min_charts", 1))
        bucket = buckets[dashboard_id]

        def add_topic(topic: str) -> None:
            for chart_id in topic_index.get(topic, []):
                if len(bucket) >= max_charts:
                    return
                if chart_id not in bucket:
                    bucket.append(chart_id)

        for topic in spec_def.get("topics", ()):
            add_topic(topic)
        if len(bucket) < min_charts:
            for topic in spec_def.get("fallback_topics", ()):
                add_topic(topic)
                if len(bucket) >= min_charts:
                    break
        if not bucket and dashboard_id != _DATA_QUALITY_ID:
            for topic in _GLOBAL_FALLBACK_TOPICS:
                add_topic(topic)
                if bucket:
                    break

    # Every chart must appear in at least one dashboard (respecting max_charts when possible).
    referenced = {chart_id for bucket in buckets.values() for chart_id in bucket}
    max_charts_by_id = {
        dashboard_id: int(DASHBOARD_SPECS.get(dashboard_id, {}).get("max_charts", 4))
        for dashboard_id in _DASHBOARD_IDS
    }
    for chart_id in ordered_ids:
        if chart_id in referenced:
            continue
        topic = topic_by_id.get(chart_id, "other")
        target = _topic_target_dashboard(topic)
        target_max = max_charts_by_id.get(target, 4)
        if target == _DATA_QUALITY_ID and target_max <= 0:
            target = "analyst-categories"
        if len(buckets[target]) >= max_charts_by_id.get(target, 4):
            target = next(
                (
                    candidate
                    for candidate in _FALLBACK_ORDER
                    if len(buckets[candidate]) < max_charts_by_id.get(candidate, 4)
                ),
                target,
            )
        buckets[target].append(chart_id)
        referenced.add(chart_id)

    # Keep charts of the same section contiguous, sections ordered by importance.
    for bucket in buckets.values():
        bucket.sort(
            key=lambda chart_id: section_rank(section_by_id.get(chart_id, SECTION_OVERVIEW))
        )

    return [
        {
            "id": dashboard_id,
            "section": section,
            "title": title,
            "description": description,
            "chart_ids": list(buckets[dashboard_id]),
        }
        for dashboard_id, section, title, description in DASHBOARD_DEFS
    ]
