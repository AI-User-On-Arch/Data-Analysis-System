"""Tests for the FastAPI dashboard API."""

import io
import json
import re
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from company.ai.service import DEFAULT_QUESTION
from company.analyze.analyzer import analyze
from company.api.app import app as module_app
from company.api.app import create_app
from company.clean.cleaner import clean_frame
from company.sample_data.generator import generate_demo_frame, write_demo_csv


@pytest.fixture
def client():
    return TestClient(create_app())


@pytest.fixture
def limited_client():
    return TestClient(create_app(question_limit=2))


def _create_demo(client, seed=42, name="demo"):
    r = client.post("/api/datasets/demo", json={"seed": seed, "name": name})
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "version": "0.1.0"}


def test_module_app_exposes_fastapi_app():
    with TestClient(module_app) as c:
        r = c.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


def test_create_demo_and_dashboard_matches_pipeline(client):
    summary = _create_demo(client)
    assert set(summary) >= {
        "id",
        "name",
        "created_at",
        "row_count",
        "column_count",
        "chart_count",
        "question_limit",
    }
    assert isinstance(summary["id"], str) and summary["id"]
    assert summary["name"] == "demo"
    assert isinstance(summary["created_at"], str) and summary["created_at"]
    assert summary["column_count"] == 8
    assert summary["chart_count"] == 19
    assert summary["question_limit"] == 5
    assert 250 <= summary["row_count"] <= 400

    did = summary["id"]
    listing = client.get("/api/datasets")
    assert listing.status_code == 200
    ids = [d["id"] for d in listing.json()["datasets"]]
    assert did in ids

    raw = generate_demo_frame(seed=42)
    cleaned = clean_frame(raw)
    analysis = analyze(cleaned.frame)

    detail_resp = client.get(f"/api/datasets/{did}")
    assert detail_resp.status_code == 200
    payload = detail_resp.json()
    assert set(payload) >= {
        "id",
        "name",
        "created_at",
        "summary",
        "key_values",
        "charts",
        "insights",
        "insight_items",
        "dashboards",
        "profile",
        "cleaning_log",
        "ai",
    }
    assert payload["id"] == did
    assert payload["name"] == "demo"

    summ = payload["summary"]
    assert set(summ) == {
        "row_count",
        "column_count",
        "duplicate_rows",
        "rows_removed_by_cleaning",
        "chart_count",
    }
    assert summ["row_count"] == summary["row_count"] == len(raw)
    assert summ["column_count"] == 8
    assert summ["rows_removed_by_cleaning"] == len(raw) - len(cleaned.frame)
    assert summ["rows_removed_by_cleaning"] == int(raw.duplicated().sum()) >= 1
    assert len(analysis.chart_specs) == 16
    # The API pipeline appends 3 data-quality charts (completeness/schema/cleaning).
    assert summ["chart_count"] == len(payload["charts"]) == 19

    profile = payload["profile"]
    assert profile["row_count"] == len(raw)
    assert profile["column_count"] == 8
    assert profile["duplicate_rows"] == summ["duplicate_rows"] == int(raw.duplicated().sum())
    assert {c["name"] for c in profile["columns"]} == set(raw.columns)

    assert len(payload["key_values"]) == len(analysis.key_values)
    assert len(payload["key_values"]) >= 1
    for kv in payload["key_values"]:
        assert {"label", "value", "tier"} <= set(kv)
        assert kv["tier"] in {"primary", "diagnostic"}

    assert len(payload["charts"]) == summary["chart_count"]
    chart_questions = []
    for chart in payload["charts"]:
        assert set(chart) == {
            "id",
            "title",
            "figure",
            "takeaway",
            "question",
            "section",
        }
        assert chart["id"] and chart["title"]
        assert isinstance(chart["takeaway"], str) and chart["takeaway"].strip()
        assert isinstance(chart["question"], str) and chart["question"].strip()
        assert chart["question"].strip().endswith("?")
        assert "_" not in chart["question"]
        assert isinstance(chart["section"], str) and chart["section"].strip()
        assert "_" not in chart["section"]
        chart_questions.append(chart["question"])
        fig = chart["figure"]
        assert isinstance(fig, dict)
        parsed = json.loads(json.dumps(fig))
        assert parsed.get("data") and "layout" in parsed
    assert len(chart_questions) == len(set(chart_questions)) == 19

    assert len(payload["insights"]) == len(analysis.insights) and len(payload["insights"]) >= 1
    assert len(payload["insight_items"]) == len(payload["insights"])
    assert [item["text"] for item in payload["insight_items"]] == payload["insights"]
    assert len(payload["cleaning_log"]) == len(cleaned.actions)
    for entry in payload["cleaning_log"]:
        assert set(entry) == {"rule", "column", "rows_affected", "detail"}
        assert entry["rows_affected"] > 0

    assert payload["ai"] == {
        "default_question": DEFAULT_QUESTION,
        "question_limit": 5,
    }


def test_unknown_dataset_returns_404(client):
    assert client.get("/api/datasets/does-not-exist").status_code == 404
    r = client.post(
        "/api/datasets/does-not-exist/questions",
        json={"conversation_id": None, "question": "How many rows are there?"},
    )
    assert r.status_code == 404


def test_ingest_csv_and_bad_paths(client, tmp_path):
    path = tmp_path / "demo.csv"
    write_demo_csv(path, seed=42)
    raw = generate_demo_frame(seed=42)
    cleaned = clean_frame(raw)

    r = client.post("/api/datasets/ingest", json={"path": str(path), "name": "from_csv"})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["name"] == "from_csv"
    assert data["column_count"] == 8
    assert data["row_count"] == len(raw)
    assert data["chart_count"] == 19
    assert data["question_limit"] == 5

    detail = client.get(f"/api/datasets/{data['id']}").json()
    assert detail["summary"]["rows_removed_by_cleaning"] == len(raw) - len(cleaned.frame)

    missing = client.post(
        "/api/datasets/ingest", json={"path": str(tmp_path / "missing.csv"), "name": "x"}
    )
    assert missing.status_code == 400

    bad = tmp_path / "notes.txt"
    bad.write_text("unsupported\n")
    unsupported = client.post(
        "/api/datasets/ingest", json={"path": str(bad), "name": "x"}
    )
    assert unsupported.status_code == 400


def test_default_question_auto_conversation_and_free(client):
    ds = _create_demo(client)
    did = ds["id"]
    r = client.post(
        f"/api/datasets/{did}/questions",
        json={"conversation_id": None, "question": DEFAULT_QUESTION},
    )
    assert r.status_code == 200, r.text
    first = r.json()
    assert set(first) == {
        "conversation_id",
        "question",
        "answer",
        "sources",
        "grounded",
        "question_count",
        "question_limit",
        "remaining",
        "is_default",
    }
    assert isinstance(first["conversation_id"], str) and first["conversation_id"]
    assert first["question"] == DEFAULT_QUESTION
    assert first["answer"].strip()
    assert "Numeric (" not in first["answer"]
    assert isinstance(first["sources"], list) and first["sources"]
    for source in first["sources"]:
        assert isinstance(source, str) and source.strip()
        assert ":" not in source and "_" not in source, source
    assert first["grounded"] is True
    assert first["is_default"] is True
    assert first["question_count"] == 0
    assert first["question_limit"] == 5
    assert first["remaining"] == 5

    cid = first["conversation_id"]
    r2 = client.post(
        f"/api/datasets/{did}/questions",
        json={"conversation_id": cid, "question": f"  {DEFAULT_QUESTION}  "},
    )
    assert r2.status_code == 200
    second = r2.json()
    assert second["conversation_id"] == cid
    assert second["is_default"] is True
    assert second["question_count"] == 0
    assert second["remaining"] == 5


def test_question_answers_use_real_numbers(client):
    ds = _create_demo(client)
    did = ds["id"]
    payload = client.get(f"/api/datasets/{did}").json()
    cleaned_rows = len(clean_frame(generate_demo_frame(seed=42)).frame)
    assert cleaned_rows < payload["summary"]["row_count"]
    r = client.post(
        f"/api/datasets/{did}/questions",
        json={"conversation_id": None, "question": "How many rows are there?"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["is_default"] is False
    assert body["grounded"] is True
    assert f"{cleaned_rows:,}" in body["answer"]
    assert body["question_count"] == 1
    assert body["remaining"] == 4

    unknown = client.post(
        f"/api/datasets/{did}/questions",
        json={"conversation_id": None, "question": "Who won the 2022 World Cup?"},
    )
    assert unknown.status_code == 200
    ub = unknown.json()
    assert ub["grounded"] is False
    assert ub["answer"].strip()
    assert any(
        token in ub["answer"].lower()
        for token in ("can't", "cannot", "not able", "unable", "don't have")
    )


def test_question_limit_429_and_conversation_isolation(limited_client):
    ds = _create_demo(limited_client)
    did = ds["id"]
    assert ds["question_limit"] == 2

    conv = "conv-a"
    for i in (1, 2):
        r = limited_client.post(
            f"/api/datasets/{did}/questions",
            json={"conversation_id": conv, "question": f"How many rows are there? ({i})"},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["question_count"] == i
        assert body["question_limit"] == 2
        assert body["remaining"] == 2 - i
        assert body["is_default"] is False
        assert body["conversation_id"] == conv

    over = limited_client.post(
        f"/api/datasets/{did}/questions",
        json={"conversation_id": conv, "question": "How many rows are there? (3)"},
    )
    assert over.status_code == 429
    err = over.json()
    assert set(err) >= {"detail", "limit", "question_count"}
    assert err["limit"] == 2
    assert err["question_count"] == 2
    assert isinstance(err["detail"], str) and err["detail"]

    # default question stays free even after exhaustion
    free = limited_client.post(
        f"/api/datasets/{did}/questions",
        json={"conversation_id": conv, "question": DEFAULT_QUESTION},
    )
    assert free.status_code == 200
    fb = free.json()
    assert fb["is_default"] is True
    assert fb["question_count"] == 2
    assert fb["remaining"] == 0

    # another conversation has its own quota
    other = limited_client.post(
        f"/api/datasets/{did}/questions",
        json={"conversation_id": "conv-b", "question": "How many rows are there?"},
    )
    assert other.status_code == 200
    ob = other.json()
    assert ob["question_count"] == 1
    assert ob["remaining"] == 1


def test_blank_question_422(client):
    ds = _create_demo(client)
    did = ds["id"]
    for q in ("", "   ", "\t\n"):
        r = client.post(
            f"/api/datasets/{did}/questions",
            json={"conversation_id": None, "question": q},
        )
        assert r.status_code == 422, (q, r.status_code, r.text)


# ---------------------------------------------------------------------------
# file upload endpoint
# ---------------------------------------------------------------------------

_UPLOAD_CSV = (
    b"region,units,price\n"
    b"North,10,1.5\n"
    b"South,20,2.5\n"
    b"North,30,3.5\n"
    b"East,40,4.0\n"
)


def test_upload_csv_returns_summary_charts_and_account_isolation(client):
    r = client.post(
        "/api/datasets/upload",
        files={"file": ("sales.csv", _UPLOAD_CSV, "text/csv")},
        data={"name": "Q4 Sales"},
    )
    assert r.status_code == 201, r.text
    summary = r.json()
    assert set(summary) == {
        "id",
        "name",
        "created_at",
        "row_count",
        "column_count",
        "chart_count",
        "question_limit",
    }
    assert summary["name"] == "Q4 Sales"
    assert summary["row_count"] == 4
    assert summary["column_count"] == 3
    assert summary["chart_count"] >= 1
    assert summary["question_limit"] == 5
    assert isinstance(summary["id"], str) and summary["id"]
    assert isinstance(summary["created_at"], str) and summary["created_at"]

    did = summary["id"]
    detail = client.get(f"/api/datasets/{did}")
    assert detail.status_code == 200, detail.text
    payload = detail.json()
    assert payload["name"] == "Q4 Sales"
    assert len(payload["charts"]) == summary["chart_count"]
    assert all(chart["figure"].get("data") for chart in payload["charts"])
    for chart in payload["charts"]:
        assert isinstance(chart.get("question"), str) and chart["question"].strip()
        assert isinstance(chart.get("section"), str) and chart["section"].strip()
    assert len({chart["question"] for chart in payload["charts"]}) == len(
        payload["charts"]
    )

    # Account isolation: stored under user1 only.
    listed = client.get("/api/datasets").json()["datasets"]
    assert [item["id"] for item in listed] == [did]
    other = client.get("/api/datasets", headers={"X-COMPANY-ACCOUNT": "user2"})
    assert other.status_code == 200
    assert other.json()["datasets"] == []
    denied = client.get(f"/api/datasets/{did}", headers={"X-COMPANY-ACCOUNT": "user2"})
    assert denied.status_code == 404


def test_upload_tsv_uses_filename_stem_when_name_missing(client):
    tsv = b"region\tunits\nNorth\t10\nSouth\t20\nNorth\t30\n"
    r = client.post(
        "/api/datasets/upload",
        files={"file": ("regional-report.tsv", tsv, "text/tab-separated-values")},
    )
    assert r.status_code == 201, r.text
    summary = r.json()
    assert summary["name"] == "regional-report"
    assert summary["row_count"] == 3
    assert summary["column_count"] == 2
    assert summary["chart_count"] >= 1


def test_upload_xlsx(client):
    buffer = io.BytesIO()
    pd.DataFrame({"region": ["North", "South", "East"], "units": [10, 20, 30]}).to_excel(
        buffer, index=False, engine="openpyxl"
    )
    r = client.post(
        "/api/datasets/upload",
        files={
            "file": (
                "book.xlsx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"name": "Workbook"},
    )
    assert r.status_code == 201, r.text
    summary = r.json()
    assert summary["name"] == "Workbook"
    assert summary["row_count"] == 3
    assert summary["column_count"] == 2
    assert summary["chart_count"] >= 1
    detail = client.get(f"/api/datasets/{summary['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["charts"]) == summary["chart_count"]


def test_upload_rejects_bad_empty_and_unknown_account(client):
    # Unsupported extension
    r = client.post(
        "/api/datasets/upload",
        files={"file": ("notes.txt", b"a,b\n1,2\n", "text/plain")},
    )
    assert r.status_code == 400, r.text
    assert "supported formats" in r.json()["detail"].lower()

    # Empty body
    r = client.post("/api/datasets/upload", files={"file": ("empty.csv", b"", "text/csv")})
    assert r.status_code == 400, r.text
    assert "empty" in r.json()["detail"].lower()

    # Corrupt workbook
    r = client.post(
        "/api/datasets/upload",
        files={"file": ("broken.xlsx", b"not an xlsx", "application/octet-stream")},
    )
    assert r.status_code == 400, r.text
    assert "broken.xlsx" in r.json()["detail"]

    # Unknown account header
    r = client.post(
        "/api/datasets/upload",
        headers={"X-COMPANY-ACCOUNT": "ghost"},
        files={"file": ("sales.csv", _UPLOAD_CSV, "text/csv")},
    )
    assert r.status_code == 400, r.text
    assert r.json() == {"detail": "unknown account"}

    assert client.get("/api/datasets").json()["datasets"] == []


def test_upload_oversized_returns_413(client, monkeypatch):
    import company.api.app as app_module

    monkeypatch.setattr(app_module, "_MAX_UPLOAD_BYTES", 64)
    big = b"region,units\n" + b"North,10\n" * 20
    r = client.post("/api/datasets/upload", files={"file": ("big.csv", big, "text/csv")})
    assert r.status_code == 413, r.text
    assert "too large" in r.json()["detail"].lower()
    assert client.get("/api/datasets").json()["datasets"] == []


# ---------------------------------------------------------------------------
# bundled sample datasets through the pipeline/API
# ---------------------------------------------------------------------------

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "data" / "samples"
EXPECTED_DASHBOARD_IDS = [
    "ceo-executive-overview",
    "ceo-revenue-growth",
    "leaders-performance",
    "leaders-trends",
    "analyst-distributions",
    "analyst-correlations",
    "analyst-categories",
    "analyst-outliers",
    "analyst-data-quality",
]
SAMPLE_FILES = [
    "sales_clean.csv",
    "support_tickets.csv",
    "marketing_campaigns.csv",
    "messy_sales.csv",
    "all_categorical.csv",
    "tiny.csv",
    "sales_q1.xlsx",
]


def test_sample_datasets_upload_yield_full_dashboard_contract(client):
    for name in SAMPLE_FILES:
        path = SAMPLES_DIR / name
        assert path.is_file(), f"missing sample dataset: {path}"
        with path.open("rb") as handle:
            r = client.post(
                "/api/datasets/upload",
                files={"file": (path.name, handle, "application/octet-stream")},
                data={"name": f"sample-{path.stem}"},
            )
        assert r.status_code == 201, (name, r.text)
        summary = r.json()
        assert summary["name"] == f"sample-{path.stem}"
        assert summary["row_count"] >= 1, name
        assert summary["column_count"] >= 1, name
        assert summary["chart_count"] == len(
            client.get(f"/api/datasets/{summary['id']}").json()["charts"]
        )

        payload = client.get(f"/api/datasets/{summary['id']}").json()
        dashboards = payload["dashboards"]
        assert [d["id"] for d in dashboards] == EXPECTED_DASHBOARD_IDS, name
        by_id = {d["id"]: d for d in dashboards}
        assert by_id["analyst-data-quality"]["chart_ids"], name
        for dashboard in dashboards:
            assert isinstance(dashboard.get("headline"), str) and dashboard["headline"].strip()
            assert len(dashboard["chart_ids"]) <= 4, (name, dashboard["id"])

        charts = payload["charts"]
        assert charts, name
        chart_by_id = {chart["id"]: chart for chart in charts}
        chart_ids = set(chart_by_id)
        referenced = {cid for d in dashboards for cid in d["chart_ids"]}
        assert referenced == chart_ids, (name, chart_ids - referenced)
        for chart in charts:
            takeaway = chart.get("takeaway")
            assert isinstance(takeaway, str) and takeaway.strip(), (name, chart["id"])
            assert re.search(r"\d", takeaway), (name, chart["id"], takeaway)
            assert "Numeric (" not in takeaway
            assert isinstance(chart.get("question"), str) and chart["question"].strip()
            assert chart["question"].strip().endswith("?"), (name, chart["id"])
            assert "_" not in chart["question"], (name, chart["id"], chart["question"])
            assert isinstance(chart.get("section"), str) and chart["section"].strip()
            assert "_" not in chart["section"], (name, chart["id"], chart["section"])
        questions = [chart["question"] for chart in charts]
        assert len(questions) == len(set(questions)), name
        for dashboard in dashboards:
            sections = [chart_by_id[cid]["section"] for cid in dashboard["chart_ids"]]
            collapsed = []
            for section in sections:
                if not collapsed or collapsed[-1] != section:
                    collapsed.append(section)
            assert len(collapsed) == len(set(collapsed)), (
                name,
                dashboard["id"],
                sections,
            )

        quality_dash = by_id["analyst-data-quality"]
        quality_charts = [chart_by_id[cid] for cid in quality_dash["chart_ids"]]
        quality_questions = [chart["question"] for chart in quality_charts]
        quality_sections = [chart["section"] for chart in quality_charts]
        assert quality_questions[:2] == [
            "Which columns have missing values?",
            "How many distinct values does each column have?",
        ], (name, quality_questions)
        assert quality_sections[:2] == ["Completeness", "Schema"], (name, quality_sections)
        if payload["cleaning_log"]:
            assert quality_questions == [
                "Which columns have missing values?",
                "How many distinct values does each column have?",
                "Which cleaning rules changed the most rows?",
            ], (name, quality_questions)
            assert quality_sections == ["Completeness", "Schema", "Cleaning"], (
                name,
                quality_sections,
            )
        else:
            assert len(quality_charts) == 2, (name, quality_questions)
        assert all(
            trace.get("type") == "bar"
            for chart in quality_charts
            for trace in chart["figure"]["data"]
        ), name
        assert all(
            isinstance(item["text"], str) and item["text"].strip()
            for item in payload["insight_items"]
        ), name

        if name == "all_categorical.csv":
            assert charts
            assert "numeric" in by_id["ceo-executive-overview"]["headline"].lower() or any(
                item["category"] == "summary" for item in payload["insight_items"]
            )
            for chart in charts:
                traces = chart["figure"].get("data") or []
                assert traces, (name, chart["id"])
                assert all(trace.get("type") == "bar" for trace in traces), (
                    name,
                    chart["id"],
                    [trace.get("type") for trace in traces],
                )

        if name == "tiny.csv":
            assert summary["row_count"] == 6
            assert summary["column_count"] == 4
            assert len(charts) >= 1
            executive = by_id["ceo-executive-overview"]
            assert executive["headline"].strip()
            assert executive["kpi_labels"]
            assert payload["insights"] and all(
                isinstance(text, str) and text.strip() for text in payload["insights"]
            )
            assert all(
                re.search(r"\d", chart["takeaway"]) for chart in charts
            ), name
