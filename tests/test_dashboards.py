"""Tests for the decision-dashboard grouping and role-based visibility."""

import os
import re

import pytest
from fastapi.testclient import TestClient

from company.analyze.analyzer import analyze
from company.api.app import create_app
from company.api.serialization import record_from_stored, serialize_record
from company.api.storage import DatasetRecord, InMemoryStore
from company.charts.renderer import render_charts
from company.clean.cleaner import clean_frame
from company.ingest.reader import from_frame
from company.profile.profiler import profile_frame
from company.sample_data.generator import generate_demo_frame

EXPECTED_DASHBOARDS = [
    ("CEO", "ceo-executive-overview", "Executive Overview"),
    ("CEO", "ceo-revenue-growth", "Revenue & Growth"),
    ("Leaders", "leaders-performance", "Region & Category Performance"),
    ("Leaders", "leaders-trends", "Trends and Anomalies"),
    ("Analyst/Scientist", "analyst-distributions", "Distributions"),
    ("Analyst/Scientist", "analyst-correlations", "Correlations"),
    ("Analyst/Scientist", "analyst-categories", "Categories"),
    ("Analyst/Scientist", "analyst-outliers", "Outliers"),
    ("Analyst/Scientist", "analyst-data-quality", "Data Quality"),
]

ALL_IDS = [entry[1] for entry in EXPECTED_DASHBOARDS]
LEADER_IDS = [e[1] for e in EXPECTED_DASHBOARDS if e[0] in ("Leaders", "Analyst/Scientist")]
ANALYST_IDS = [e[1] for e in EXPECTED_DASHBOARDS if e[0] == "Analyst/Scientist"]
DEMO_CHART_COUNT = 19
DEMO_DASHBOARD_CHART_COUNTS = {
    "ceo-executive-overview": 3,
    "ceo-revenue-growth": 3,
    "leaders-performance": 3,
    "leaders-trends": 4,
    "analyst-distributions": 4,
    "analyst-correlations": 2,
    "analyst-categories": 4,
    "analyst-outliers": 3,
    "analyst-data-quality": 3,
}
DEMO_DASHBOARD_SECTIONS = {
    "ceo-executive-overview": ["Trend over time", "Top contributors", "Revenue mix"],
    "ceo-revenue-growth": ["Trend over time", "Trend over time", "Revenue mix"],
    "leaders-performance": ["Top contributors", "Top contributors", "Revenue mix"],
    "leaders-trends": [
        "Trend over time",
        "Outliers",
        "Outliers",
        "Relationships",
    ],
    "analyst-distributions": [
        "Distribution",
        "Distribution",
        "Outliers",
        "Outliers",
    ],
    "analyst-correlations": ["Relationships", "Relationships"],
    "analyst-categories": ["Categories", "Categories", "Categories", "Categories"],
    "analyst-outliers": ["Outliers", "Outliers", "Relationships"],
    "analyst-data-quality": ["Completeness", "Schema", "Cleaning"],
}


def _h(account=None):
    return {"X-COMPANY-ACCOUNT": account} if account else {}


def _post_demo(client, account=None, name="dash-demo"):
    r = client.post(
        "/api/datasets/demo",
        json={"seed": 42, "name": name},
        headers=_h(account),
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _assert_dashboards(
    payload,
    expected_ids=None,
    *,
    require_all_charts=False,
    expected_chart_counts=None,
):
    if expected_ids is None:
        expected_ids = ALL_IDS
    by_expected = {entry[1]: entry for entry in EXPECTED_DASHBOARDS}
    expected = [by_expected[did] for did in expected_ids]

    dashboards = payload.get("dashboards")
    assert isinstance(dashboards, list), "payload missing dashboards list"
    assert len(dashboards) == len(expected)
    assert [d["id"] for d in dashboards] == [e[1] for e in expected]
    assert [d["section"] for d in dashboards] == [e[0] for e in expected]
    assert [d["title"] for d in dashboards] == [e[2] for e in expected]

    chart_ids = [chart["id"] for chart in payload["charts"]]
    assert len(chart_ids) >= 1
    assert len(chart_ids) == len(set(chart_ids))
    chart_by_id = {chart["id"]: chart for chart in payload["charts"]}
    for chart in payload["charts"]:
        for key in ("question", "section"):
            value = chart.get(key)
            assert isinstance(value, str) and value.strip(), (chart.get("id"), key)
            assert "_" not in value, (chart.get("id"), key, value)
        assert chart["question"].strip().endswith("?"), chart["id"]
    questions = [chart["question"] for chart in payload["charts"]]
    assert len(questions) == len(set(questions)), "chart questions must be distinct"

    referenced = set()
    for entry in dashboards:
        assert set(entry) >= {"id", "section", "title", "description", "chart_ids"}
        assert isinstance(entry["description"], str) and entry["description"].strip()
        assert isinstance(entry["chart_ids"], list)
        assert all(isinstance(cid, str) for cid in entry["chart_ids"])
        assert set(entry["chart_ids"]) <= set(chart_ids)
        referenced.update(entry["chart_ids"])
        if expected_chart_counts is not None:
            assert len(entry["chart_ids"]) == expected_chart_counts[entry["id"]], entry["id"]
        sections = [chart_by_id[cid]["section"] for cid in entry["chart_ids"]]
        collapsed = []
        for section in sections:
            if not collapsed or collapsed[-1] != section:
                collapsed.append(section)
        assert len(collapsed) == len(set(collapsed)), (entry["id"], sections)
        if expected_chart_counts is not None:
            assert sections == DEMO_DASHBOARD_SECTIONS[entry["id"]], (entry["id"], sections)

    # Scan-path payload additions: key_values tier/caption, chart takeaway,
    # per-dashboard headline/status_chips/kpi_labels, top-level insight_items.
    key_values = payload["key_values"]
    assert isinstance(key_values, list) and key_values
    kv_labels = []
    for kv in key_values:
        assert isinstance(kv["label"], str) and kv["label"].strip()
        assert kv["tier"] in {"primary", "diagnostic"}
        if "caption" in kv:
            assert isinstance(kv["caption"], str) and kv["caption"].strip()
        kv_labels.append(kv["label"])
        low = kv["label"].strip().lower()
        if low in {"rows", "columns", "duplicate rows", "missing cells"}:
            assert kv["tier"] == "diagnostic", kv
        if low.startswith(("total ", "average ", "top ")) or low == "date range":
            assert kv["tier"] == "primary", kv
    assert {"Total revenue", "Average revenue", "Date range", "Top region"} <= set(kv_labels)
    assert {"Rows", "Columns", "Duplicate rows", "Missing cells"} <= set(kv_labels)

    insights = payload["insights"]
    insight_items = payload["insight_items"]
    assert isinstance(insight_items, list) and len(insight_items) == len(insights) >= 1
    assert [item["text"] for item in insight_items] == insights
    valid_categories = {
        "trend",
        "outlier",
        "correlation",
        "concentration",
        "quality",
        "summary",
    }
    for item in insight_items:
        assert set(item) == {"text", "category", "severity"}
        assert item["category"] in valid_categories, item
        assert item["severity"] in {"info", "attention", "ok"}, item

    for chart in payload["charts"]:
        takeaway = chart.get("takeaway")
        assert isinstance(takeaway, str) and takeaway.strip(), chart.get("id")
        assert re.search(r"\d", takeaway), f"takeaway lacks real values: {takeaway!r}"
        assert "Numeric (" not in takeaway and "column:" not in takeaway

    by_id = {entry["id"]: entry for entry in dashboards}
    for entry in dashboards:
        headline = entry.get("headline")
        assert isinstance(headline, str) and headline.strip(), entry["id"]
        assert headline.strip().endswith((".", "!", "?")), entry["id"]
        chips = entry.get("status_chips")
        assert isinstance(chips, list) and 0 <= len(chips) <= 3, entry["id"]
        for chip in chips:
            assert set(chip) == {"label", "severity"}, chip
            assert isinstance(chip["label"], str) and chip["label"].strip()
            assert chip["severity"] in {"ok", "info", "attention"}, chip
        kpi_labels = entry.get("kpi_labels")
        assert isinstance(kpi_labels, list), entry["id"]
        assert all(isinstance(label, str) for label in kpi_labels), entry["id"]
        assert set(kpi_labels) <= set(kv_labels), entry["id"]
        assert len(kpi_labels) <= 4, entry["id"]
    if "ceo-executive-overview" in by_id:
        assert 3 <= len(by_id["ceo-executive-overview"]["kpi_labels"]) <= 4
    if "analyst-data-quality" in by_id:
        quality_dash = by_id["analyst-data-quality"]
        quality_questions = [
            chart_by_id[cid]["question"] for cid in quality_dash["chart_ids"]
        ]
        assert quality_questions == [
            "Which columns have missing values?",
            "How many distinct values does each column have?",
            "Which cleaning rules changed the most rows?",
        ], quality_questions
        assert set(quality_dash["kpi_labels"]) <= {
            "Rows",
            "Columns",
            "Duplicate rows",
            "Missing cells",
        }
    if require_all_charts:
        assert referenced == set(chart_ids), "every chart must be referenced by a dashboard"


def test_dashboards_payload_visibility_by_role_in_memory(monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    with TestClient(create_app(store=InMemoryStore())) as client:
        ceo_ds = _post_demo(client, None, name="ceo-demo")  # default = user1 = ceo
        leader_ds = _post_demo(client, "user2", name="leader-demo")
        analyst_ds = _post_demo(client, "user4", name="analyst-demo")

        # no header -> default user1 (CEO) -> all 9 dashboards
        ceo = client.get(f"/api/datasets/{ceo_ds}")
        assert ceo.status_code == 200
        ceo_payload = ceo.json()
        assert len(ceo_payload["charts"]) == DEMO_CHART_COUNT
        _assert_dashboards(
            ceo_payload,
            ALL_IDS,
            require_all_charts=True,
            expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS,
        )
        assert client.get(f"/api/datasets/{ceo_ds}", headers=_h("user1")).json()[
            "dashboards"
        ] == ceo_payload["dashboards"]

        # leader -> 7 (Leaders + Analyst/Scientist, no CEO)
        leader = client.get(f"/api/datasets/{leader_ds}", headers=_h("user2"))
        assert leader.status_code == 200
        leader_payload = leader.json()
        _assert_dashboards(
            leader_payload, LEADER_IDS, expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS
        )
        assert "CEO" not in {d["section"] for d in leader_payload["dashboards"]}

        # data_analyst -> 5 (Analyst/Scientist only, incl. Data Quality)
        analyst = client.get(f"/api/datasets/{analyst_ds}", headers=_h("user4"))
        assert analyst.status_code == 200
        analyst_payload = analyst.json()
        _assert_dashboards(
            analyst_payload, ANALYST_IDS, expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS
        )
        assert {d["section"] for d in analyst_payload["dashboards"]} == {"Analyst/Scientist"}

        # second accounts with same roles see the same filtered set
        ds_u3 = _post_demo(client, "user3", name="leader2-demo")
        _assert_dashboards(
            client.get(f"/api/datasets/{ds_u3}", headers=_h("user3")).json(),
            LEADER_IDS,
            expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS,
        )
        ds_u5 = _post_demo(client, "user5", name="analyst2-demo")
        _assert_dashboards(
            client.get(f"/api/datasets/{ds_u5}", headers=_h("user5")).json(),
            ANALYST_IDS,
            expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS,
        )

        # filtered order remains a subsequence of the global order
        assert [d["id"] for d in leader_payload["dashboards"]] == [
            did for did in ALL_IDS if did in LEADER_IDS
        ]
        assert [d["id"] for d in analyst_payload["dashboards"]] == [
            did for did in ALL_IDS if did in ANALYST_IDS
        ]


def test_demo_grouped_box_takeaway_compares_groups_not_spread(monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    with TestClient(create_app(store=InMemoryStore())) as client:
        ds = _post_demo(client, None, name="box-demo")
        payload = client.get(f"/api/datasets/{ds}").json()

    assert len(payload["charts"]) == DEMO_CHART_COUNT
    box_charts = [
        chart
        for chart in payload["charts"]
        if (chart.get("figure") or {}).get("data")
        and all(trace.get("type") == "box" for trace in chart["figure"]["data"])
    ]
    assert len(box_charts) >= 2
    grouped = [chart for chart in box_charts if len(chart["figure"]["data"]) >= 2]
    spread = [chart for chart in box_charts if len(chart["figure"]["data"]) == 1]
    assert grouped and spread
    grouped_chart = next(
        (chart for chart in grouped if "region" in str(chart.get("title", "")).lower()),
        grouped[0],
    )
    spread_chart = next(
        (chart for chart in spread if "spread" in str(chart.get("title", "")).lower()),
        spread[0],
    )
    grouped_takeaway = grouped_chart["takeaway"]
    spread_takeaway = spread_chart["takeaway"]
    assert grouped_takeaway != spread_takeaway
    # Grouped box takeaway compares groups (highest/lowest/median/range).
    assert grouped_takeaway.strip().endswith((".", "!", "?"))
    assert any(
        token in grouped_takeaway.lower()
        for token in ("highest", "lowest", "median", "widest", "range")
    ), grouped_takeaway
    assert any(name in grouped_takeaway for name in ("South", "West", "North", "Unknown")), (
        grouped_takeaway
    )
    assert "outlier" not in grouped_takeaway.lower()
    # Spread box takeaway describes the distribution/outliers, with real values.
    assert any(
        token in spread_takeaway.lower() for token in ("outlier", "spread", "iqr")
    ), spread_takeaway
    assert re.search(r"\d", grouped_takeaway) and re.search(r"\d", spread_takeaway)


# ---------------------------------------------------------------------------
# PostgreSQL persistence/reload
# ---------------------------------------------------------------------------


def _pg_dsn():
    return (os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL") or "").strip()


def _pg_available():
    dsn = _pg_dsn()
    if not dsn:
        pytest.skip("PostgreSQL tests skipped: set TEST_DATABASE_URL or DATABASE_URL")
    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover - depends on env
        pytest.skip(f"psycopg not installed: {exc}")
    try:
        with psycopg.connect(dsn, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
    except Exception as exc:  # pragma: no cover - depends on env
        pytest.skip(f"PostgreSQL not reachable at {dsn}: {exc}")
    return dsn


def _truncate(dsn):
    import psycopg

    with psycopg.connect(dsn) as conn:
        conn.execute("TRUNCATE questions, conversations, datasets RESTART IDENTITY CASCADE")


@pytest.fixture
def pg_store(monkeypatch):
    dsn = _pg_available()
    from company.db.store import PostgresStore

    pg = PostgresStore(dsn)
    pg.ensure_schema()
    _truncate(dsn)
    try:
        yield pg
    finally:
        _truncate(dsn)


def test_dashboards_role_visibility_survives_postgres_reload(pg_store, monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    dsn = pg_store.dsn

    with TestClient(create_app(store=pg_store)) as client:
        ceo_ds = _post_demo(client, None, name="pg-ceo")
        leader_ds = _post_demo(client, "user2", name="pg-leader")
        analyst_ds = _post_demo(client, "user4", name="pg-analyst")

        ceo_payload = client.get(f"/api/datasets/{ceo_ds}").json()
        assert len(ceo_payload["charts"]) == DEMO_CHART_COUNT
        _assert_dashboards(
            ceo_payload,
            ALL_IDS,
            require_all_charts=True,
            expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS,
        )
        leader_payload = client.get(f"/api/datasets/{leader_ds}", headers=_h("user2")).json()
        _assert_dashboards(
            leader_payload, LEADER_IDS, expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS
        )
        analyst_payload = client.get(f"/api/datasets/{analyst_ds}", headers=_h("user4")).json()
        _assert_dashboards(
            analyst_payload, ANALYST_IDS, expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS
        )

    # Reload through a brand-new store against the same database
    from company.db.store import PostgresStore

    with TestClient(create_app(store=PostgresStore(dsn))) as client2:
        reloaded_ceo = client2.get(f"/api/datasets/{ceo_ds}")
        assert reloaded_ceo.status_code == 200
        ceo2 = reloaded_ceo.json()
        _assert_dashboards(
            ceo2,
            ALL_IDS,
            require_all_charts=True,
            expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS,
        )
        assert ceo2["dashboards"] == ceo_payload["dashboards"]
        assert [c["id"] for c in ceo2["charts"]] == [c["id"] for c in ceo_payload["charts"]]
        assert ceo2["summary"] == ceo_payload["summary"]

        leader2 = client2.get(f"/api/datasets/{leader_ds}", headers=_h("user2")).json()
        _assert_dashboards(
            leader2, LEADER_IDS, expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS
        )
        assert leader2["dashboards"] == leader_payload["dashboards"]

        analyst2 = client2.get(f"/api/datasets/{analyst_ds}", headers=_h("user4")).json()
        _assert_dashboards(
            analyst2, ANALYST_IDS, expected_chart_counts=DEMO_DASHBOARD_CHART_COUNTS
        )
        assert analyst2["dashboards"] == analyst_payload["dashboards"]


# ---------------------------------------------------------------------------
# backwards compatibility with old-shaped stored records
# ---------------------------------------------------------------------------


def _old_shaped_record_row():
    raw = generate_demo_frame(seed=42)
    ingest = from_frame(raw, "legacy-demo", filename="legacy-demo.csv", format="csv")
    profile = profile_frame(raw)
    clean = clean_frame(raw)
    analysis = analyze(clean.frame)
    charts = render_charts(clean.frame, analysis.chart_specs)
    record = DatasetRecord(
        id="legacy-ds",
        name="legacy demo",
        created_at="2026-01-01T00:00:00+00:00",
        frame=raw,
        ingest=ingest,
        profile=profile,
        clean=list(clean.actions),
        clean_frame=clean.frame,
        analysis=analysis,
        charts=charts,
    )
    row = serialize_record(record)
    analysis_old = row["analysis"]
    # Old records stored only 8 charts and lacked the narrative fields.
    analysis_old["chart_specs"] = (analysis_old.get("chart_specs") or [])[:8]
    analysis_old["summary_stats"] = {
        key: value
        for key, value in (analysis_old.get("summary_stats") or {}).items()
        if key in ("rows", "columns")
    }
    analysis_old["key_values"] = [
        {"label": kv["label"], "value": kv["value"], "unit": kv.get("unit")}
        for kv in analysis_old.get("key_values") or []
    ]
    row["chart_specs"] = (row.get("chart_specs") or [])[:8]
    row["charts"] = [
        {"id": chart["id"], "title": chart["title"], "figure": chart["figure"]}
        for chart in (row.get("charts") or [])[:8]
    ]
    return row


def _assert_old_shaped_defaults(payload):
    assert payload["key_values"]
    for kv in payload["key_values"]:
        assert kv["tier"] in {"primary", "diagnostic"}, kv
    assert len(payload["insight_items"]) == len(payload["insights"]) >= 1
    for item in payload["insight_items"]:
        assert item["category"] in {
            "trend",
            "outlier",
            "correlation",
            "concentration",
            "quality",
            "summary",
        }
        assert item["severity"] in {"info", "attention", "ok"}
    assert len(payload["charts"]) == 8
    chart_ids = {chart["id"] for chart in payload["charts"]}
    assert len(payload["dashboards"]) == 9
    by_id = {entry["id"]: entry for entry in payload["dashboards"]}
    assert by_id["analyst-data-quality"]["chart_ids"] == []
    referenced = {cid for entry in payload["dashboards"] for cid in entry["chart_ids"]}
    assert referenced == chart_ids, "old 8-chart record must keep every chart referenced"
    for entry in payload["dashboards"]:
        assert isinstance(entry["headline"], str) and entry["headline"].strip()
        assert isinstance(entry["status_chips"], list) and len(entry["status_chips"]) <= 3
        assert isinstance(entry["kpi_labels"], list)
    for chart in payload["charts"]:
        assert isinstance(chart["takeaway"], str) and chart["takeaway"].strip()
        assert isinstance(chart.get("question"), str) and chart["question"].strip()
        assert chart["question"].strip().endswith("?")
        assert "_" not in chart["question"]
        assert isinstance(chart.get("section"), str) and chart["section"].strip()
        assert "_" not in chart["section"]
    questions = [chart["question"] for chart in payload["charts"]]
    assert len(questions) == len(set(questions))
    chart_by_id = {chart["id"]: chart for chart in payload["charts"]}
    for entry in payload["dashboards"]:
        sections = [chart_by_id[cid]["section"] for cid in entry["chart_ids"]]
        collapsed = []
        for section in sections:
            if not collapsed or collapsed[-1] != section:
                collapsed.append(section)
        assert len(collapsed) == len(set(collapsed)), (entry["id"], sections)


def test_old_shaped_record_serializes_with_defaults_in_memory(monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    old_record = record_from_stored(_old_shaped_record_row())
    store = InMemoryStore()
    store.add(old_record)
    with TestClient(create_app(store=store)) as client:
        response = client.get(f"/api/datasets/{old_record.id}")
        assert response.status_code == 200, response.text
        payload = response.json()
    _assert_old_shaped_defaults(payload)


def test_old_shaped_record_serializes_with_defaults_in_postgres(pg_store, monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    old_record = record_from_stored(_old_shaped_record_row())
    pg_store.add(old_record)
    dsn = pg_store.dsn

    from company.db.store import PostgresStore

    with TestClient(create_app(store=PostgresStore(dsn))) as client:
        response = client.get(f"/api/datasets/{old_record.id}")
        assert response.status_code == 200, response.text
        payload = response.json()
    _assert_old_shaped_defaults(payload)
