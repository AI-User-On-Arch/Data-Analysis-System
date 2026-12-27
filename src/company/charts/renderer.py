"""Deterministic Plotly chart renderer: ChartSpec + frame -> plain JSON figure."""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from pandas.api.types import is_bool_dtype, is_numeric_dtype

from company.analyze.analyzer import ChartSpec

_KINDS = {"histogram", "bar", "line", "scatter", "box", "heatmap"}
_AGGS = {"sum", "mean", "count"}

_COLORS = [
    "#E0A800",
    "#E8740C",
    "#D64545",
    "#7E57C2",
    "#A98BD8",
    "#8A6D3B",
    "#B5651D",
    "#6E6962",
]
_CORR_SCALE = [[0.0, "#7E57C2"], [0.5, "#F3F1EE"], [1.0, "#E0A800"]]
_COUNT_SCALE = [[0.0, "#F3F1EE"], [1.0, "#E0A800"]]


# ---------------------------------------------------------------------------
# helpers


def _round(value: Any, digits: int = 4) -> float | None:
    number = _to_float(value)
    if number is None:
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


def _label(value: Any) -> Any:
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
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return int(value) if value.is_integer() else value
    if isinstance(value, (bool, int, str)):
        return value
    return str(value)


def _labels(series: pd.Series) -> pd.Series:
    return series.map(_label)


def _labels_list(series: pd.Series) -> list[Any]:
    return [_label(v) for v in series.tolist()]


def _floats_list(series: pd.Series, digits: int = 4) -> list[float | None]:
    return [_round(v, digits) for v in pd.to_numeric(series, errors="coerce").tolist()]


def _require_column(frame: pd.DataFrame, column: Any) -> None:
    if column is None or column not in frame.columns:
        raise ValueError(f"Column not found in frame: {column!r}")


def _resolve_agg(spec: ChartSpec, has_y: bool) -> str:
    if spec.aggregation is None:
        return "count" if not has_y else "sum"
    if spec.aggregation not in _AGGS:
        raise ValueError(f"Unsupported aggregation: {spec.aggregation!r}")
    if not has_y:
        return "count"
    return spec.aggregation


def _top_n(spec: ChartSpec, default: int = 12) -> int:
    raw = spec.params.get("top_n", default)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = default
    return max(1, value)


def _sanitize(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, bool, int)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {str(k): _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, np.generic):
        return _sanitize(obj.item())
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    try:
        if pd.isna(obj):
            return None
    except (TypeError, ValueError):
        pass
    return str(obj)


def _finalize(
    fig: go.Figure,
    spec: ChartSpec,
    x_title: str | None = None,
    y_title: str | None = None,
) -> dict[str, Any]:
    fig.update_layout(
        title=dict(text=spec.title),
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=_COLORS,
        margin=dict(l=64, r=28, t=56, b=56),
        showlegend=len(fig.data) > 1,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        font=dict(family="Noto Sans, Inter, sans-serif", size=13),
    )
    if x_title:
        fig.update_xaxes(title_text=x_title)
    if y_title:
        fig.update_yaxes(title_text=y_title)
    return _sanitize(json.loads(fig.to_json()))


# ---------------------------------------------------------------------------
# chart renderers


def _render_histogram(frame: pd.DataFrame, spec: ChartSpec) -> dict[str, Any]:
    _require_column(frame, spec.x)
    values = pd.to_numeric(frame[spec.x], errors="coerce").dropna()
    n = int(len(values))
    bins = spec.params.get("bins")
    if not isinstance(bins, int) or isinstance(bins, bool) or bins < 1:
        bins = int(min(30, max(5, round(math.sqrt(n))))) if n > 0 else 10
    fig = go.Figure(
        go.Histogram(
            x=[_round(v) for v in values.tolist()],
            nbinsx=bins,
            name=str(spec.x),
            marker=dict(color=_COLORS[0], line=dict(color="#FFFFFF", width=1)),
        )
    )
    return _finalize(fig, spec, x_title=str(spec.x), y_title="Count")


def _render_bar(frame: pd.DataFrame, spec: ChartSpec) -> dict[str, Any]:
    params = spec.params if isinstance(spec.params, dict) else {}
    raw_items = params.get("items")
    if isinstance(raw_items, list):
        labels: list[str] = []
        values: list[int | float] = []
        for item in raw_items:
            if isinstance(item, dict):
                label = item.get("label")
                value = item.get("value")
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                label, value = item[0], item[1]
            else:
                continue
            number = _to_float(value)
            if number is None:
                continue
            labels.append(str(label if label is not None else ""))
            values.append(int(number) if float(number).is_integer() else round(number, 4))
        fig = go.Figure(
            go.Bar(
                x=labels,
                y=values,
                name=str(params.get("series_name") or spec.y or "Value"),
                marker=dict(color=_COLORS[0]),
            )
        )
        x_title = str(params.get("x_title") or spec.x or "Category")
        y_title = str(params.get("y_title") or spec.y or "Value")
        return _finalize(fig, spec, x_title=x_title, y_title=y_title)
    _require_column(frame, spec.x)
    has_y = spec.y is not None
    if has_y:
        _require_column(frame, spec.y)
    agg = _resolve_agg(spec, has_y)
    top_n = _top_n(spec, 12)

    x_raw = frame[spec.x]
    is_period = pd.api.types.is_datetime64_any_dtype(x_raw.dtype)
    work = pd.DataFrame(index=frame.index)
    x_title = str(spec.x)
    if is_period:
        dt = pd.to_datetime(x_raw, errors="coerce")
        granularity = spec.params.get("granularity", "auto")
        if granularity not in ("month", "day"):
            n_distinct = int(dt.dropna().nunique())
            granularity = "month" if n_distinct > 60 else "day"
        if granularity == "month":
            work["x"] = dt.dt.strftime("%Y-%m")
            work["ord"] = dt.dt.year * 100 + dt.dt.month
            x_title = f"{spec.x} (month)"
        else:
            work["x"] = dt.dt.strftime("%Y-%m-%d")
            work["ord"] = dt.dt.year * 10000 + dt.dt.month * 100 + dt.dt.day
    else:
        work["x"] = _labels(x_raw).to_numpy()
    if agg == "count":
        work["y"] = 1.0
        effective = "sum"
    else:
        work["y"] = pd.to_numeric(frame[spec.y], errors="coerce").to_numpy()
        effective = agg
    work = work.dropna(subset=["x"])
    if agg != "count":
        work = work.dropna(subset=["y"])

    y_title = "Count" if agg == "count" else f"{agg.title()} of {spec.y}"
    if work.empty:
        fig = go.Figure()
        return _finalize(fig, spec, x_title=x_title, y_title=y_title)

    group_by = spec.group_by
    if group_by:
        _require_column(frame, group_by)
        work["g"] = _labels(frame[group_by]).fillna("Unknown").to_numpy()
        group_totals = work.groupby("g")["y"].sum().sort_values(ascending=False)
        keep_groups = [str(g) for g in group_totals.head(10).index]
        work["g"] = work["g"].astype(str)
        work = work[work["g"].isin(keep_groups)]
        if work.empty:
            fig = go.Figure()
            return _finalize(fig, spec, x_title=x_title, y_title=y_title)
        pivot = work.pivot_table(
            index="x", columns="g", values="y", aggfunc=effective, fill_value=0
        )
        x_totals = pivot.sum(axis=1).sort_values(ascending=False)
        keep_x = list(x_totals.head(top_n).index)
        pivot = pivot.loc[keep_x]
        traces = []
        for i, group_name in enumerate(keep_groups):
            if group_name not in pivot.columns:
                continue
            traces.append(
                go.Bar(
                    name=group_name,
                    x=[_label(v) for v in pivot.index.tolist()],
                    y=[_round(v) for v in pivot[group_name].tolist()],
                    marker=dict(color=_COLORS[i % len(_COLORS)]),
                )
            )
        fig = go.Figure(data=traces)
        fig.update_layout(barmode="group")
        return _finalize(fig, spec, x_title=x_title, y_title=y_title)

    if is_period:
        grouped = work.groupby("x")["y"].agg(effective)
        order = work.groupby("x")["ord"].first().sort_values().index
        grouped = grouped.reindex(order)
    else:
        grouped = work.groupby("x", sort=False)["y"].agg(effective)
        grouped = grouped.sort_values(ascending=False).head(top_n)
    if agg == "count":
        y_values = [int(round(v)) for v in grouped.tolist()]
    else:
        y_values = [_round(v) for v in grouped.tolist()]
    fig = go.Figure(
        go.Bar(
            x=[_label(v) for v in grouped.index.tolist()],
            y=y_values,
            name=spec.y if has_y else "Count",
            marker=dict(color=_COLORS[0]),
        )
    )
    return _finalize(fig, spec, x_title=x_title, y_title=y_title)


def _render_line(frame: pd.DataFrame, spec: ChartSpec) -> dict[str, Any]:
    _require_column(frame, spec.x)
    has_y = spec.y is not None
    if has_y:
        _require_column(frame, spec.y)
    agg = _resolve_agg(spec, has_y)
    if not has_y:
        agg = "count"

    x_raw = frame[spec.x]
    work = pd.DataFrame(index=frame.index)
    if pd.api.types.is_datetime64_any_dtype(x_raw.dtype):
        dt = pd.to_datetime(x_raw, errors="coerce")
        granularity = spec.params.get("granularity", "auto")
        n_distinct = int(dt.dropna().nunique())
        if granularity == "auto":
            granularity = "month" if n_distinct > 60 else "day"
        if granularity == "month":
            work["x"] = dt.dt.strftime("%Y-%m")
            work["ord"] = dt.dt.year * 100 + dt.dt.month
            x_title = f"{spec.x} (month)"
        else:
            work["x"] = dt.dt.strftime("%Y-%m-%d")
            work["ord"] = dt.dt.year * 10000 + dt.dt.month * 100 + dt.dt.day
            x_title = str(spec.x)
    else:
        labels = _labels(x_raw)
        work["x"] = labels
        if is_numeric_dtype(x_raw.dtype):
            work["ord"] = pd.to_numeric(x_raw, errors="coerce")
        else:
            work["ord"] = pd.Series(pd.factorize(labels, sort=False)[0], index=frame.index)
        x_title = str(spec.x)

    if agg == "count":
        work["y"] = 1.0
        effective = "sum"
    else:
        work["y"] = pd.to_numeric(frame[spec.y], errors="coerce")
        effective = agg

    work = work.dropna(subset=["x", "ord"])
    if agg != "count":
        work = work.dropna(subset=["y"])

    y_title = "Count" if agg == "count" else f"{agg.title()} of {spec.y}"
    if work.empty:
        fig = go.Figure()
        return _finalize(fig, spec, x_title=x_title, y_title=y_title)

    group_by = spec.group_by
    if group_by:
        _require_column(frame, group_by)
        work["g"] = _labels(frame[group_by]).fillna("Unknown").to_numpy()
        group_totals = work.groupby("g")["y"].sum().sort_values(ascending=False)
        keep_groups = list(group_totals.head(10).index)
        work = work[work["g"].isin(keep_groups)]
        pivot = work.pivot_table(index="x", columns="g", values="y", aggfunc=effective)
        order = work.groupby("x")["ord"].first().sort_values().index
        pivot = pivot.reindex(order)
        traces = []
        for i, group_name in enumerate(keep_groups):
            if group_name not in pivot.columns:
                continue
            traces.append(
                go.Scatter(
                    name=str(group_name),
                    x=[str(v) for v in pivot.index.tolist()],
                    y=[_round(v) for v in pivot[group_name].tolist()],
                    mode="lines+markers",
                    line=dict(color=_COLORS[i % len(_COLORS)], width=2),
                    marker=dict(size=5),
                )
            )
        fig = go.Figure(data=traces)
        return _finalize(fig, spec, x_title=x_title, y_title=y_title)

    series = work.groupby("x")["y"].agg(effective)
    order = work.groupby("x")["ord"].first().sort_values().index
    series = series.reindex(order)
    fig = go.Figure(
        go.Scatter(
            name=spec.y if has_y else "Count",
            x=[str(v) for v in series.index.tolist()],
            y=[_round(v) for v in series.tolist()],
            mode="lines+markers",
            line=dict(color=_COLORS[0], width=2.4),
            marker=dict(size=5),
        )
    )
    return _finalize(fig, spec, x_title=x_title, y_title=y_title)


def _render_scatter(frame: pd.DataFrame, spec: ChartSpec) -> dict[str, Any]:
    _require_column(frame, spec.x)
    _require_column(frame, spec.y)
    x = pd.to_numeric(frame[spec.x], errors="coerce")
    y = pd.to_numeric(frame[spec.y], errors="coerce")
    mask = x.notna() & y.notna()
    xs = x[mask].tolist()
    ys = y[mask].tolist()
    if len(xs) > 3000:
        step = math.ceil(len(xs) / 3000)
        xs = xs[::step]
        ys = ys[::step]
    fig = go.Figure(
        go.Scatter(
            x=[_round(v) for v in xs],
            y=[_round(v) for v in ys],
            mode="markers",
            name=f"{spec.y} vs {spec.x}",
            marker=dict(
                size=8,
                opacity=0.65,
                color=_COLORS[0],
                line=dict(width=0.5, color="#FFFFFF"),
            ),
        )
    )
    correlation = spec.params.get("correlation")
    if isinstance(correlation, (int, float)) and math.isfinite(correlation):
        fig.add_annotation(
            x=0.02,
            y=0.98,
            xref="paper",
            yref="paper",
            xanchor="left",
            yanchor="top",
            text=f"r = {float(correlation):.2f}",
            showarrow=False,
            font=dict(size=12, color="#6E6962"),
        )
    return _finalize(fig, spec, x_title=str(spec.x), y_title=str(spec.y))


def _render_box(frame: pd.DataFrame, spec: ChartSpec) -> dict[str, Any]:
    # Accept y as the numeric value column, or x alone when no split is wanted.
    value_col = spec.y if spec.y is not None else spec.x
    _require_column(frame, value_col)
    group_col = spec.x if spec.y is not None and spec.x else None
    values = pd.to_numeric(frame[value_col], errors="coerce")
    work = pd.DataFrame({"y": values.to_numpy()})
    traces = []
    if group_col:
        _require_column(frame, group_col)
        work["x"] = _labels(frame[group_col]).fillna("Unknown").to_numpy()
        work = work.dropna(subset=["y"])
        if not work.empty:
            counts = work["x"].value_counts()
            top_groups = list(counts.head(_top_n(spec, 10)).index)
            for i, group_name in enumerate(top_groups):
                group_values = work.loc[work["x"] == group_name, "y"]
                traces.append(
                    go.Box(
                        y=[_round(v) for v in group_values.tolist()],
                        name=str(group_name),
                        boxpoints="outliers",
                        marker=dict(color=_COLORS[i % len(_COLORS)]),
                    )
                )
    else:
        clean_values = work["y"].dropna()
        traces.append(
            go.Box(
                y=[_round(v) for v in clean_values.tolist()],
                name=str(value_col),
                boxpoints="outliers",
                marker=dict(color=_COLORS[0]),
            )
        )
    fig = go.Figure(data=traces)
    return _finalize(
        fig,
        spec,
        x_title=group_col if group_col else None,
        y_title=str(value_col),
    )


def _render_heatmap(frame: pd.DataFrame, spec: ChartSpec) -> dict[str, Any]:
    mode = spec.params.get("mode")
    if mode is None:
        mode = "crosstab" if (spec.x and spec.y) else "correlation"

    if mode == "crosstab":
        if not spec.x or not spec.y:
            raise ValueError("Crosstab heatmap requires both x and y columns")
        _require_column(frame, spec.x)
        _require_column(frame, spec.y)
        row = frame[spec.y].map(_label).fillna("Unknown").map(str)
        col = frame[spec.x].map(_label).fillna("Unknown").map(str)
        work = pd.DataFrame({"row": row.to_numpy(), "col": col.to_numpy()})
        agg = spec.params.get("aggregation", "count")
        value_col = spec.params.get("value")
        if agg == "mean" and isinstance(value_col, str) and value_col in frame.columns:
            work["value"] = pd.to_numeric(frame[value_col], errors="coerce").to_numpy()
            table = work.pivot_table(index="row", columns="col", values="value", aggfunc="mean")
        else:
            table = pd.crosstab(work["row"], work["col"])
        rows = table.sum(axis=1).sort_values(ascending=False).head(12).index
        cols = table.sum(axis=0).sort_values(ascending=False).head(12).index
        table = table.loc[rows, cols]
        if agg == "mean" and not table.empty:
            z_values = [[_round(v) for v in r] for r in table.to_numpy()]
        else:
            z_values = [[int(round(v)) for v in r] for r in table.to_numpy()]
        fig = go.Figure(
            go.Heatmap(
                z=z_values,
                x=[str(c) for c in table.columns],
                y=[str(r) for r in table.index],
                colorscale=_COUNT_SCALE,
                hovertemplate="%{y} / %{x}: %{z}<extra></extra>",
            )
        )
        return _finalize(fig, spec, x_title=str(spec.x), y_title=str(spec.y))

    columns = spec.params.get("columns")
    if columns is None:
        columns = [
            c
            for c in frame.columns
            if is_numeric_dtype(frame[c].dtype) and not is_bool_dtype(frame[c].dtype)
        ]
    else:
        columns = [str(c) for c in columns if str(c) in frame.columns]
    columns = [
        c
        for c in columns
        if c in frame.columns
        and is_numeric_dtype(frame[c].dtype)
        and not is_bool_dtype(frame[c].dtype)
    ][:12]
    if len(columns) < 2:
        raise ValueError("Correlation heatmap requires at least two numeric columns")
    numeric_df = frame[columns].apply(pd.to_numeric, errors="coerce")
    corr = numeric_df.corr()
    z_values = [[_round(v) for v in r] for r in corr.to_numpy()]
    text = [["" if v is None else f"{v:.2f}" for v in row] for row in z_values]
    labels = [str(c) for c in corr.columns]
    fig = go.Figure(
        go.Heatmap(
            z=z_values,
            x=labels,
            y=labels,
            zmin=-1,
            zmax=1,
            colorscale=_CORR_SCALE,
            text=text,
            texttemplate="%{text}",
            hovertemplate="%{y} vs %{x}: %{z:.2f}<extra></extra>",
        )
    )
    return _finalize(fig, spec)


# ---------------------------------------------------------------------------
# public API


def render_chart(frame: pd.DataFrame, spec: ChartSpec) -> dict[str, Any]:
    """Render one ChartSpec against a frame into a plain JSON-safe figure dict."""
    if not isinstance(spec, ChartSpec):
        raise ValueError("spec must be a ChartSpec")
    if spec.kind not in _KINDS:
        raise ValueError(f"Unknown chart kind: {spec.kind!r}")
    if spec.kind == "histogram":
        return _render_histogram(frame, spec)
    if spec.kind == "bar":
        return _render_bar(frame, spec)
    if spec.kind == "line":
        return _render_line(frame, spec)
    if spec.kind == "scatter":
        return _render_scatter(frame, spec)
    if spec.kind == "box":
        return _render_box(frame, spec)
    return _render_heatmap(frame, spec)


def render_charts(frame: pd.DataFrame, specs: list[ChartSpec]) -> list[dict[str, Any]]:
    """Render many specs, keeping each spec's id and title alongside its figure."""
    return [
        {
            "id": spec.id,
            "title": spec.title,
            "figure": render_chart(frame, spec),
        }
        for spec in specs
    ]
