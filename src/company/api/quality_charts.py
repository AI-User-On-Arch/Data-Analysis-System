"""Data-quality chart specs built from the raw profile and cleaning log."""

from __future__ import annotations

from typing import Any

from company.analyze.analyzer import ChartSpec
from company.api.chart_meta import title_label

_MAX_BARS = 12


def _sorted_items(pairs: list[tuple[str, int]]) -> list[dict[str, Any]]:
    """Largest values first (stable for ties), labels humanized."""
    ordered = sorted(pairs, key=lambda item: -item[1])[:_MAX_BARS]
    return [{"label": title_label(label), "value": int(value)} for label, value in ordered]


def _bar_spec(
    chart_id: str,
    *,
    title: str,
    topic: str,
    y_column: str,
    items: list[dict[str, Any]],
    x_title: str,
    y_title: str,
    extra: dict[str, Any] | None = None,
) -> ChartSpec:
    params: dict[str, Any] = {
        "topic": topic,
        "items": items,
        "x_title": x_title,
        "y_title": y_title,
    }
    if extra:
        params.update(extra)
    return ChartSpec(
        id=chart_id,
        kind="bar",
        title=title,
        x="column",
        y=y_column,
        aggregation=None,
        params=params,
    )


def build_quality_chart_specs(
    profile: Any,
    actions: list[Any] | None = None,
    *,
    start_index: int = 1,
) -> list[ChartSpec]:
    """Return 2-3 data-quality chart specs (empty when the dataset has no columns)."""
    columns = list(getattr(profile, "columns", None) or [])
    if not columns:
        return []

    specs: list[ChartSpec] = []
    next_index = max(1, int(start_index))

    def next_id() -> str:
        nonlocal next_index
        chart_id = f"chart-{next_index}"
        next_index += 1
        return chart_id

    raw_rows = int(getattr(profile, "row_count", 0) or 0)
    missing_items = _sorted_items(
        [
            (str(getattr(col, "name", "")), int(getattr(col, "missing", 0) or 0))
            for col in columns
            if str(getattr(col, "name", "")).strip()
        ]
    )
    if missing_items:
        specs.append(
            _bar_spec(
                next_id(),
                title="Missing values by column",
                topic="quality_missing",
                y_column="missing_cells",
                items=missing_items,
                x_title="Column",
                y_title="Missing cells",
                extra={"raw_rows": raw_rows},
            )
        )

    distinct_items = _sorted_items(
        [
            (str(getattr(col, "name", "")), int(getattr(col, "distinct", 0) or 0))
            for col in columns
            if str(getattr(col, "name", "")).strip()
        ]
    )
    if distinct_items:
        specs.append(
            _bar_spec(
                next_id(),
                title="Distinct values by column",
                topic="quality_distinct",
                y_column="distinct_values",
                items=distinct_items,
                x_title="Column",
                y_title="Distinct values",
            )
        )

    rule_totals: dict[str, int] = {}
    for action in actions or []:
        rule = str(getattr(action, "rule", "") or "").strip()
        if not rule:
            continue
        try:
            rows_affected = int(getattr(action, "rows_affected", 0) or 0)
        except (TypeError, ValueError):
            rows_affected = 0
        rule_totals[rule] = rule_totals.get(rule, 0) + rows_affected
    if rule_totals:
        cleaning_items = _sorted_items(list(rule_totals.items()))
        if cleaning_items:
            specs.append(
                _bar_spec(
                    next_id(),
                    title="Rows affected by cleaning rule",
                    topic="quality_cleaning",
                    y_column="rows_affected",
                    items=cleaning_items,
                    x_title="Cleaning rule",
                    y_title="Rows affected",
                )
            )
    return specs
