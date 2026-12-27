"""Tests for chart rendering to plain Plotly JSON dicts."""

import json

import numpy as np
import pandas as pd
import pytest

from company.analyze.analyzer import ChartSpec, analyze
from company.charts.renderer import render_chart, render_charts


@pytest.fixture
def chart_frame():
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=6, freq="D"),
            "region": ["North", "South", "North", "East", "South", "North"],
            "units": [2, 5, 3, 7, 1, 4],
            "revenue": [20.0, 55.0, 31.5, 70.0, 12.0, 40.0],
        }
    )


def _assert_valid_figure(fig):
    assert isinstance(fig, dict)
    parsed = json.loads(json.dumps(fig))  # plain JSON round-trip
    assert isinstance(parsed.get("data"), list) and len(parsed["data"]) >= 1
    assert isinstance(parsed.get("layout"), dict)
    return parsed


def test_render_chart_singular(chart_frame):
    spec = ChartSpec(id="h1", kind="histogram", title="Units histogram", x="units")
    fig = render_chart(chart_frame, spec)
    parsed = _assert_valid_figure(fig)
    trace = parsed["data"][0]
    assert trace["type"] == "histogram"
    assert sorted(trace["x"]) == sorted(chart_frame["units"].tolist())


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(kind="histogram", x="units"),
        dict(kind="bar", x="region", y="revenue", aggregation="sum"),
        dict(kind="line", x="date", y="revenue"),
        dict(kind="scatter", x="units", y="revenue"),
        dict(kind="box", x="region", y="revenue"),
    ],
)
def test_render_each_common_kind(chart_frame, kwargs):
    spec = ChartSpec(id="c1", title="Chart", **kwargs)
    fig = render_chart(chart_frame, spec)
    _assert_valid_figure(fig)


def test_bar_aggregation_values(chart_frame):
    spec = ChartSpec(
        id="b1", kind="bar", title="Revenue by region", x="region", y="revenue", aggregation="sum"
    )
    fig = render_chart(chart_frame, spec)
    parsed = _assert_valid_figure(fig)
    trace = parsed["data"][0]
    assert trace.get("type") in (None, "bar")

    xs, ys = trace.get("x"), trace.get("y")
    if xs and isinstance(xs[0], str):
        mapping = dict(zip(xs, ys))
    else:
        mapping = dict(zip(ys, xs))
    assert mapping["North"] == pytest.approx(91.5)
    assert mapping["South"] == pytest.approx(67.0)
    assert mapping["East"] == pytest.approx(70.0)


def test_line_and_scatter_real_values(chart_frame):
    line = ChartSpec(id="l1", kind="line", title="Revenue over time", x="date", y="revenue")
    parsed_line = _assert_valid_figure(render_chart(chart_frame, line))
    trace = parsed_line["data"][0]
    assert trace["type"] == "scatter" or trace["type"] == "line"
    assert [float(v) for v in trace["y"]] == pytest.approx(
        [20.0, 55.0, 31.5, 70.0, 12.0, 40.0]
    )

    scatter = ChartSpec(id="s1", kind="scatter", title="Units vs revenue", x="units", y="revenue")
    parsed_scatter = _assert_valid_figure(render_chart(chart_frame, scatter))
    st = parsed_scatter["data"][0]
    assert [float(v) for v in st["x"]] == pytest.approx([2, 5, 3, 7, 1, 4])
    assert [float(v) for v in st["y"]] == pytest.approx([20.0, 55.0, 31.5, 70.0, 12.0, 40.0])


def test_render_charts_batch_and_ids():
    rng = np.random.default_rng(0)
    n = 30
    df = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=n, freq="D"),
            "region": rng.choice(["North", "South", "East"], size=n),
            "units": rng.integers(1, 15, size=n),
            "revenue": np.round(rng.uniform(10, 300, size=n), 2),
        }
    )
    specs = analyze(df).chart_specs
    assert len(specs) >= 1
    rendered = render_charts(df, specs)
    assert isinstance(rendered, list)
    assert len(rendered) == len(specs)
    for item, spec in zip(rendered, specs):
        assert set(item) == {"id", "title", "figure"}
        assert item["id"] == spec.id
        assert item["title"] == spec.title
        _assert_valid_figure(item["figure"])


def test_render_charts_empty_list(chart_frame):
    assert render_charts(chart_frame, []) == []


def test_unknown_kind_raises_value_error(chart_frame):
    bad = ChartSpec(id="x", kind="pie", title="Unsupported", x="region")
    with pytest.raises(ValueError):
        render_chart(chart_frame, bad)
    with pytest.raises(ValueError):
        render_charts(chart_frame, [bad])
