"""Tests for sample data, ingest, profile, clean and analyze modules."""

import json

import numpy as np
import pandas as pd
import pytest

from company.analyze.analyzer import AnalysisResult, ChartSpec, KeyValue, analyze
from company.clean.cleaner import CleaningAction, CleanResult, clean_frame
from company.ingest.reader import IngestResult, from_frame, read_file
from company.profile.profiler import ColumnProfile, DataProfile, profile_frame
from company.sample_data.generator import generate_demo_frame, write_demo_csv

DEMO_COLUMNS = [
    "order_id",
    "date",
    "region",
    "product",
    "category",
    "units",
    "unit_price",
    "revenue",
]
CHART_KINDS = {"histogram", "bar", "line", "scatter", "box", "heatmap"}


# ---------------------------------------------------------------------------
# demo generator
# ---------------------------------------------------------------------------


def test_demo_generator_columns_size_and_determinism():
    df = generate_demo_frame(seed=42)
    assert list(df.columns) == DEMO_COLUMNS
    assert 250 <= len(df) <= 400
    # default seed is 42 -> same frame as explicit seed=42
    assert df.equals(generate_demo_frame())
    assert df.equals(generate_demo_frame(seed=42))
    other = generate_demo_frame(seed=7)
    assert len(other) == len(df)
    assert not df.equals(other)


def test_demo_generator_is_dirty():
    df = generate_demo_frame(seed=42)
    assert df.duplicated().sum() >= 1, "demo data must contain duplicate rows"
    nan_cells = int(df.isna().sum().sum())
    empty_cells = 0
    for col in df.columns:
        s = df[col]
        if s.dtype == object or pd.api.types.is_string_dtype(s):
            empty_cells += int((s.astype(str) == "").sum())
    assert nan_cells + empty_cells >= 1, "demo data must contain missing values"
    ws = 0
    for col in df.columns:
        s = df[col]
        if s.dtype == object or pd.api.types.is_string_dtype(s):
            vals = s.dropna().astype(str)
            ws += int((vals != vals.str.strip()).sum())
    assert ws >= 1, "demo data must contain untrimmed whitespace"


# ---------------------------------------------------------------------------
# ingest reader
# ---------------------------------------------------------------------------


def test_write_demo_csv_and_read_file(tmp_path):
    path = tmp_path / "demo.csv"
    write_demo_csv(path, seed=42)
    assert path.exists() and path.stat().st_size > 0
    raw = generate_demo_frame(seed=42)

    res = read_file(path)
    assert isinstance(res, IngestResult)
    assert len(res.frame) == len(raw)
    assert list(res.frame.columns) == DEMO_COLUMNS
    assert res.filename == path.name
    assert res.schema is not None


def test_from_frame_defaults_and_overrides():
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    res = from_frame(df, "unit-test")
    assert res.frame.equals(df)
    assert res.source == "unit-test"
    assert res.filename == "generated"
    assert res.format == "generated"

    res2 = from_frame(df, "src", filename="f.csv", format="csv")
    assert res2.source == "src"
    assert res2.filename == "f.csv"
    assert res2.format == "csv"


def test_read_file_errors(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_file(tmp_path / "missing.csv")
    bad = tmp_path / "data.txt"
    bad.write_text("not a supported format\n")
    with pytest.raises(ValueError):
        read_file(bad)


def test_read_xlsx_roundtrip(tmp_path):
    df = pd.DataFrame({"region": ["North", "South"], "units": [3, 7]})
    path = tmp_path / "sample.xlsx"
    df.to_excel(path, index=False)
    res = read_file(path)
    assert len(res.frame) == 2
    assert list(res.frame.columns) == ["region", "units"]
    assert res.frame["units"].tolist() == [3, 7]


# ---------------------------------------------------------------------------
# profiler
# ---------------------------------------------------------------------------


def test_profile_frame_real_numbers(jsonable):
    df = pd.DataFrame(
        {
            "region": ["North", "South", "North", None, "North"],
            "units": [1, 2, 3, np.nan, 5],
            "price": [1.5, 2.0, 3.5, 4.0, 5.5],
            "sold_at": pd.to_datetime(
                ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]
            ),
            "active": [True, False, True, True, False],
            "note": [
                "customer asked for a delayed delivery",
                "invoice paid in full last week",
                "refund requested by the buyer",
                "expedited shipping was approved",
                "order arrived slightly damaged",
            ],
        }
    )
    prof = profile_frame(df)
    assert isinstance(prof, DataProfile)
    assert prof.row_count == 5
    assert prof.column_count == 6
    assert prof.duplicate_rows == 0
    assert all(isinstance(c, ColumnProfile) for c in prof.columns)
    cols = {c.name: c for c in prof.columns}
    assert set(cols) == set(df.columns)

    region = cols["region"]
    assert region.count == 4
    assert region.missing == 1
    assert region.missing_pct == pytest.approx(20.0)
    assert region.distinct == 2
    assert region.semantic_type == "categorical"
    assert set(region.examples) <= {"North", "South"}
    assert "North" in region.examples

    units = cols["units"]
    assert units.semantic_type == "numeric"
    assert units.count == 4
    assert units.missing == 1
    assert units.missing_pct == pytest.approx(20.0)
    assert units.distinct == 4
    assert units.min == pytest.approx(1)
    assert units.max == pytest.approx(5)
    assert units.mean == pytest.approx(2.75)

    price = cols["price"]
    assert price.missing == 0
    assert price.min == pytest.approx(1.5)
    assert price.max == pytest.approx(5.5)
    assert price.mean == pytest.approx(3.3)

    assert cols["sold_at"].semantic_type == "datetime"
    assert cols["active"].semantic_type == "boolean"

    for col in prof.columns:
        assert isinstance(col.dtype, str) and col.dtype
        assert col.semantic_type in {"numeric", "categorical", "datetime", "text", "boolean"}
        assert isinstance(col.examples, list)

    # results must be plain JSON (no numpy scalars / NaN)
    json.dumps(jsonable(prof), allow_nan=False)


def test_profile_counts_duplicates():
    df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
    prof = profile_frame(df)
    assert prof.row_count == 3
    assert prof.duplicate_rows == 1


def test_profile_identifies_text_column():
    df = pd.DataFrame(
        {"note": [f"customer note number {i} with extra words" for i in range(40)]}
    )
    prof = profile_frame(df)
    assert prof.columns[0].semantic_type == "text"
    assert prof.columns[0].distinct == 40


# ---------------------------------------------------------------------------
# cleaner
# ---------------------------------------------------------------------------


@pytest.fixture
def dirty_frame():
    return pd.DataFrame(
        {
            "region": [" North ", " South ", "South", "", " North ", None],
            "units": ["1", "2", "2", "3", "bad", "6"],
            "price": [1.0, 2.0, 2.0, np.nan, 5.0, np.nan],
            "sold_at": [
                "2024-01-01",
                "2024-01-02",
                "2024-01-02",
                "bad-date",
                "2024-01-05",
                "2024-01-06",
            ],
        }
    )


def test_clean_frame_values_and_no_mutation(dirty_frame, jsonable):
    original = dirty_frame.copy(deep=True)
    res = clean_frame(dirty_frame)
    assert isinstance(res, CleanResult)
    # input must not be mutated
    assert dirty_frame.equals(original)

    out = res.frame
    assert len(out) == 5  # duplicate row collapsed after trimming
    assert list(out.columns) == list(dirty_frame.columns)

    assert out["region"].tolist() == ["North", "South", "Unknown", "North", "Unknown"]
    assert out["units"].tolist() == [1, 2, 3, 2.5, 6]
    assert out["price"].tolist() == [1, 2, 2, 5, 2]
    assert out["region"].isna().sum() == 0
    assert out["units"].isna().sum() == 0
    assert out["price"].isna().sum() == 0
    for v in out["region"].tolist():
        assert isinstance(v, str) and v == v.strip()

    assert "bad-date" not in out["sold_at"].astype(str).tolist()
    parsed_dates = pd.to_datetime(out["sold_at"], errors="coerce")
    assert parsed_dates.notna().sum() == 5
    assert all(ts.year == 2024 for ts in parsed_dates)

    assert isinstance(res.actions, list) and len(res.actions) >= 2
    for action in res.actions:
        assert isinstance(action, CleaningAction)
        assert isinstance(action.rule, str) and action.rule.strip()
        assert action.column is None or isinstance(action.column, str)
        assert isinstance(action.rows_affected, int) and action.rows_affected > 0
        json.dumps(jsonable(action), allow_nan=False)


def test_clean_frame_is_deterministic(dirty_frame):
    a = clean_frame(dirty_frame)
    b = clean_frame(dirty_frame)
    assert a.frame.equals(b.frame)
    sig_a = [(x.rule, x.column, x.rows_affected) for x in a.actions]
    sig_b = [(x.rule, x.column, x.rows_affected) for x in b.actions]
    assert sig_a == sig_b


def test_clean_demo_frame_reduces_dirt():
    raw = generate_demo_frame(seed=42)
    res = clean_frame(raw)
    out = res.frame
    assert len(out) < len(raw)
    assert len(raw) - len(out) == int(raw.duplicated().sum())
    assert out.duplicated().sum() == 0
    assert out.isna().sum().sum() == 0
    # numeric target columns must be numeric after cleaning
    assert pd.api.types.is_numeric_dtype(out["units"])
    assert pd.api.types.is_numeric_dtype(out["revenue"])
    assert all(a.rows_affected > 0 for a in res.actions)
    assert len(res.actions) >= 1


# ---------------------------------------------------------------------------
# analyzer
# ---------------------------------------------------------------------------


def _mixed_frame(seed=0):
    rng = np.random.default_rng(seed)
    n = 40
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=n, freq="D"),
            "region": rng.choice(["North", "South", "East"], size=n),
            "product": rng.choice(["A", "B", "C", "D"], size=n),
            "units": rng.integers(1, 20, size=n),
            "revenue": np.round(rng.uniform(10, 500, size=n), 2),
        }
    )


def test_analyze_mixed_frame_contract(jsonable):
    df = _mixed_frame()
    res = analyze(df)
    assert isinstance(res, AnalysisResult)
    assert 1 <= len(res.chart_specs) <= 19
    ids = [s.id for s in res.chart_specs]
    assert len(ids) == len(set(ids))
    for spec in res.chart_specs:
        assert isinstance(spec, ChartSpec)
        assert spec.kind in CHART_KINDS
        assert isinstance(spec.title, str) and spec.title.strip()
        if spec.x is not None:
            assert spec.x in df.columns
        else:
            # column-less specs (e.g. correlation heatmap) name columns in params
            assert spec.kind == "heatmap"
            assert spec.params.get("columns")
        if spec.y is not None:
            assert spec.y in df.columns
        if spec.group_by is not None:
            assert spec.group_by in df.columns
        assert isinstance(spec.params, dict)
        json.dumps(jsonable(spec), allow_nan=False)

    assert len(res.key_values) >= 1
    for kv in res.key_values:
        assert isinstance(kv, KeyValue)
        assert isinstance(kv.label, str) and kv.label.strip()
        assert kv.value is not None
    assert len(res.insights) >= 1
    assert all(isinstance(i, str) and i.strip() for i in res.insights)
    assert isinstance(res.summary_stats, dict)
    json.dumps(jsonable(res), allow_nan=False)


def test_analyze_respects_max_charts():
    df = _mixed_frame(seed=3)
    res = analyze(df, max_charts=3)
    assert 1 <= len(res.chart_specs) <= 3
    res8 = analyze(df, max_charts=8)
    assert len(res8.chart_specs) <= 8


def test_analyze_numeric_only_and_categorical_only(jsonable):
    nums = pd.DataFrame(
        {
            "a": np.arange(1, 31),
            "b": np.linspace(0, 10, 30),
            "c": np.arange(30) * 2.5,
        }
    )
    r1 = analyze(nums)
    assert 1 <= len(r1.chart_specs) <= 19
    for spec in r1.chart_specs:
        assert spec.kind in CHART_KINDS
        if spec.x is not None:
            assert spec.x in nums.columns
    assert len(r1.key_values) >= 1
    json.dumps(jsonable(r1), allow_nan=False)

    cats = pd.DataFrame(
        {"region": ["A", "B", "A", "C"] * 5, "channel": ["web", "store"] * 10}
    )
    r2 = analyze(cats)
    assert 1 <= len(r2.chart_specs) <= 19
    for spec in r2.chart_specs:
        assert spec.kind in CHART_KINDS
        if spec.x is not None:
            assert spec.x in cats.columns
    json.dumps(jsonable(r2), allow_nan=False)


def test_analyze_tiny_frames(jsonable):
    tiny = pd.DataFrame({"region": ["North", "South"], "units": [1, 5]})
    res = analyze(tiny)
    assert 0 <= len(res.chart_specs) <= 19
    json.dumps(jsonable(res), allow_nan=False)

    one = pd.DataFrame({"units": [3]})
    res_one = analyze(one)
    assert 0 <= len(res_one.chart_specs) <= 19
    assert len(res_one.key_values) >= 0
    json.dumps(jsonable(res_one), allow_nan=False)
