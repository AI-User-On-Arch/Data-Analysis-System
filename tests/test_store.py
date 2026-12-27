"""Store protocol tests: InMemoryStore + PostgresStore (skipped if DB unreachable)."""

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import pytest

from company.ai.provider import AIContext, ProviderAnswer
from company.ai.service import (
    DEFAULT_QUESTION,
    AIService,
    QuestionLimitExceeded,
)
from company.analyze.analyzer import analyze
from company.api.storage import (
    DatasetNotFoundError,
    DatasetRecord,
    InMemoryStore,
    Storage,
)
from company.charts.renderer import render_charts
from company.clean.cleaner import clean_frame
from company.ingest.reader import from_frame
from company.profile.profiler import profile_frame
from company.sample_data.generator import generate_demo_frame


def _pg_dsn() -> str:
    return (os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL") or "").strip()


def _pg_available() -> str:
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


def _truncate(dsn: str) -> None:
    import psycopg

    with psycopg.connect(dsn) as conn:
        conn.execute("TRUNCATE questions, conversations, datasets RESTART IDENTITY CASCADE")


@pytest.fixture(params=["memory", "postgres"])
def store(request):
    if request.param == "memory":
        yield InMemoryStore()
        return
    dsn = _pg_available()
    from company.db.store import PostgresStore

    pg = PostgresStore(dsn)
    pg.ensure_schema()
    _truncate(dsn)
    try:
        yield pg
    finally:
        _truncate(dsn)


@pytest.fixture
def pg_store():
    dsn = _pg_available()
    from company.db.store import PostgresStore

    pg = PostgresStore(dsn)
    pg.ensure_schema()
    _truncate(dsn)
    try:
        yield pg
    finally:
        _truncate(dsn)


def _small_record(dataset_id="ds-small", name="small"):
    raw = pd.DataFrame(
        {
            "region": ["North", "South", "North", "East"],
            "units": [2, 5, 3, 7],
            "revenue": [20.0, 55.0, 31.5, 70.0],
        }
    )
    ingest = from_frame(raw, "small.csv", filename="small.csv", format="csv")
    profile = profile_frame(raw)
    clean = clean_frame(raw)
    analysis = analyze(clean.frame)
    charts = render_charts(clean.frame, analysis.chart_specs)
    return DatasetRecord(
        id=dataset_id,
        name=name,
        created_at="2026-01-01T00:00:00+00:00",
        frame=raw,
        ingest=ingest,
        profile=profile,
        clean=list(clean.actions),
        clean_frame=clean.frame,
        analysis=analysis,
        charts=charts,
    )


def _ensure_datasets(store, *dataset_ids):
    """Create placeholder dataset rows so conversation FK constraints hold."""
    for dataset_id in dataset_ids:
        if store.get(dataset_id) is None:
            store.add(_small_record(dataset_id, dataset_id))


def _ctx():
    frame = pd.DataFrame({"region": ["North", "South"], "units": [1, 2]})
    return AIContext(dataset_name="store-test", frame=frame, analysis=analyze(frame))


class CountingProvider:
    name = "counting"

    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail
        self._lock = threading.Lock()

    def answer(self, question, context):
        with self._lock:
            self.calls += 1
            fail = self.fail
        if fail:
            raise RuntimeError("provider down")
        return ProviderAnswer(
            text=f"answer for {question}",
            sources=["frame"],
            grounded=True,
        )


class SlowProvider:
    name = "slow"

    def __init__(self):
        self.calls = 0
        self._lock = threading.Lock()

    def answer(self, question, context):
        with self._lock:
            self.calls += 1
        time.sleep(0.02)
        return ProviderAnswer(text="slow answer", sources=[], grounded=True)


# ---------------------------------------------------------------------------
# protocol + dataset persistence
# ---------------------------------------------------------------------------


def test_stores_implement_storage_protocol():
    assert isinstance(InMemoryStore(), Storage)
    dsn = _pg_available()
    from company.db.store import PostgresStore

    assert isinstance(PostgresStore(dsn), Storage)


def test_store_dataset_roundtrip(store):
    record = _small_record()
    store.add(record)

    got = store.get(record.id)
    assert got is not None
    assert got.id == record.id and got.name == record.name
    assert got.created_at.startswith("2026-01-01")
    assert len(got.frame) == 4
    assert list(got.frame.columns) == ["region", "units", "revenue"]
    assert got.frame["region"].tolist() == ["North", "South", "North", "East"]
    assert got.frame["units"].tolist() == [2, 5, 3, 7]
    assert got.frame["revenue"].tolist() == pytest.approx([20.0, 55.0, 31.5, 70.0])
    assert len(got.clean_frame) == len(record.clean_frame)
    assert list(got.clean_frame.columns) == list(record.clean_frame.columns)

    assert len(got.charts) == len(record.charts) >= 1
    assert [c["id"] for c in got.charts] == [c["id"] for c in record.charts]
    assert [c["title"] for c in got.charts] == [c["title"] for c in record.charts]
    assert got.charts[0]["figure"]["data"]

    assert got.profile.row_count == 4
    assert got.profile.column_count == 3
    assert [c.name for c in got.profile.columns] == ["region", "units", "revenue"]
    assert len(got.analysis.chart_specs) == len(record.analysis.chart_specs)
    assert len(got.analysis.key_values) == len(record.analysis.key_values)
    assert got.analysis.insights == record.analysis.insights
    assert len(got.clean) == len(record.clean)
    assert got.ingest.source == "small.csv"
    assert got.ingest.filename == "small.csv"
    assert got.ingest.format == "csv"
    assert list(got.ingest.schema) == ["region", "units", "revenue"]

    assert store.get("does-not-exist") is None
    listing = store.list_all()
    assert [r.id for r in listing] == [record.id]

    # same id upserts instead of duplicating
    updated = _small_record(dataset_id=record.id, name="renamed")
    store.add(updated)
    rows = store.list_all()
    assert [r.id for r in rows] == [record.id]
    assert rows[0].name == "renamed"


# ---------------------------------------------------------------------------
# conversations / questions persistence
# ---------------------------------------------------------------------------


def test_store_conversation_and_questions_roundtrip(store):
    _ensure_datasets(store, "ds-1", "ds-2")
    assert store.get_conversation("conv-1") is None
    assert store.list_questions("conv-1") == []

    assert store.reserve_question("conv-1", "ds-1", 5) == (1, 5)
    assert store.reserve_question("conv-1", "ds-1", 5) == (2, 5)
    assert store.touch_conversation("conv-1", "ds-1", 5) == (2, 5)

    conv = store.get_conversation("conv-1")
    assert conv is not None
    assert conv["id"] == "conv-1"
    assert conv["dataset_id"] == "ds-1"
    assert conv["question_limit"] == 5
    assert conv["question_count"] == 2
    assert isinstance(conv["created_at"], str) and conv["created_at"]

    qid1 = store.record_question(
        "conv-1", "ds-1", "How many rows?", "The dataset has 4 rows.", ["rows"], True, False
    )
    qid2 = store.record_question(
        "conv-1", "ds-1", DEFAULT_QUESTION, "Overview answer.", ["rows", "columns"], True, True
    )
    assert isinstance(qid1, int) and qid1 > 0
    assert isinstance(qid2, int) and qid2 > qid1

    questions = store.list_questions("conv-1")
    assert len(questions) == 2
    assert [q["question"] for q in questions] == ["How many rows?", DEFAULT_QUESTION]
    assert questions[0]["answer"] == "The dataset has 4 rows."
    assert questions[0]["sources"] == ["rows"]
    assert questions[0]["grounded"] is True
    assert questions[0]["is_default"] is False
    assert questions[0]["dataset_id"] == "ds-1"
    assert questions[1]["is_default"] is True
    assert questions[1]["sources"] == ["rows", "columns"]
    assert store.list_questions("other-conv") == []

    store.release_question("conv-1")
    assert store.get_conversation("conv-1")["question_count"] == 1
    store.release_question("unknown-conv")  # must not crash
    assert store.get_conversation("unknown-conv") is None

    # default trace creates the conversation with count 0
    assert store.touch_conversation("conv-default", "ds-2", 5) == (0, 5)


def test_store_unknown_dataset_raises_and_leaves_no_rows(store):
    assert store.get("ghost-dataset") is None
    assert store.get_conversation("conv-missing") is None

    with pytest.raises(DatasetNotFoundError) as exc:
        store.reserve_question("conv-missing", "ghost-dataset", 5)
    assert exc.value.dataset_id == "ghost-dataset"
    assert store.get_conversation("conv-missing") is None
    assert store.list_questions("conv-missing") == []

    with pytest.raises(DatasetNotFoundError):
        store.touch_conversation("conv-missing-2", "ghost-dataset", 5)
    assert store.get_conversation("conv-missing-2") is None

    with pytest.raises(DatasetNotFoundError):
        store.record_question(
            "conv-missing-3", "ghost-dataset", "q?", "a", [], True, False
        )
    assert store.get_conversation("conv-missing-3") is None
    assert store.list_questions("conv-missing-3") == []

    if not isinstance(store, InMemoryStore):
        import psycopg

        with psycopg.connect(store.dsn) as conn:
            counts = conn.execute(
                "SELECT (SELECT count(*) FROM datasets), "
                "(SELECT count(*) FROM conversations), "
                "(SELECT count(*) FROM questions)"
            ).fetchone()
        assert tuple(counts) == (0, 0, 0)


# ---------------------------------------------------------------------------
# AIService wired to a store
# ---------------------------------------------------------------------------


def test_service_with_store_default_question_free(store):
    _ensure_datasets(store, "ds-1")
    provider = CountingProvider()
    svc = AIService(provider, question_limit=2, store=store)
    ctx = _ctx()

    for _ in range(5):
        ans = svc.ask("conv-default", DEFAULT_QUESTION, ctx, is_default=True, dataset_id="ds-1")
        assert ans.question_count == 0
        assert ans.question_limit == 2
        assert ans.remaining == 2
        assert ans.grounded is True
    assert provider.calls == 5
    assert svc.remaining("conv-default") == 2
    conv = store.get_conversation("conv-default")
    assert conv is not None and conv["question_count"] == 0 and conv["question_limit"] == 2
    assert len(store.list_questions("conv-default")) == 5
    assert all(q["is_default"] for q in store.list_questions("conv-default"))

    user = svc.ask("conv-default", "How many rows?", ctx, dataset_id="ds-1")
    assert user.question_count == 1 and user.remaining == 1
    assert provider.calls == 6


def test_service_with_store_five_user_questions_sixth_raises_before_provider(store):
    _ensure_datasets(store, "ds-1")
    provider = CountingProvider()
    svc = AIService(provider, question_limit=5, store=store)
    ctx = _ctx()

    for i in range(1, 6):
        ans = svc.ask("conv-limit", f"How many rows? ({i})", ctx, dataset_id="ds-1")
        assert ans.question_count == i
        assert ans.remaining == 5 - i
        assert provider.calls == i

    with pytest.raises(QuestionLimitExceeded) as exc:
        svc.ask("conv-limit", "How many rows? (6)", ctx, dataset_id="ds-1")
    assert exc.value.limit == 5
    assert exc.value.count == 5
    # sixth must be rejected before the provider is called
    assert provider.calls == 5
    assert svc.remaining("conv-limit") == 0
    assert store.get_conversation("conv-limit")["question_count"] == 5
    assert len(store.list_questions("conv-limit")) == 5


def test_service_with_store_conversations_isolated(store):
    _ensure_datasets(store, "ds-1")
    provider = CountingProvider()
    svc = AIService(provider, question_limit=1, store=store)
    ctx = _ctx()

    first = svc.ask("conv-a", "q1", ctx, dataset_id="ds-1")
    assert first.question_count == 1 and first.remaining == 0
    with pytest.raises(QuestionLimitExceeded):
        svc.ask("conv-a", "q2", ctx, dataset_id="ds-1")
    assert provider.calls == 1

    second = svc.ask("conv-b", "q1", ctx, dataset_id="ds-1")
    assert second.question_count == 1 and second.remaining == 0
    assert provider.calls == 2
    assert store.get_conversation("conv-a")["question_count"] == 1
    assert store.get_conversation("conv-b")["question_count"] == 1
    assert svc.remaining("never-seen") == 1


def test_service_with_store_releases_reservation_on_provider_failure(store):
    _ensure_datasets(store, "ds-1")
    provider = CountingProvider(fail=True)
    svc = AIService(provider, question_limit=1, store=store)
    ctx = _ctx()

    with pytest.raises(RuntimeError):
        svc.ask("conv-fail", "first question", ctx, dataset_id="ds-1")
    assert provider.calls == 1
    assert svc.remaining("conv-fail") == 1
    assert store.get_conversation("conv-fail")["question_count"] == 0
    assert store.list_questions("conv-fail") == []

    provider.fail = False
    ans = svc.ask("conv-fail", "retry question", ctx, dataset_id="ds-1")
    assert ans.question_count == 1 and ans.remaining == 0
    assert provider.calls == 2
    assert len(store.list_questions("conv-fail")) == 1


def test_service_with_store_blank_question_does_not_reserve(store):
    provider = CountingProvider()
    svc = AIService(provider, question_limit=2, store=store)
    ctx = _ctx()

    with pytest.raises(ValueError):
        svc.ask("conv-blank", "   ", ctx, dataset_id="ds-1")
    assert provider.calls == 0
    assert svc.remaining("conv-blank") == 2
    assert store.get_conversation("conv-blank") is None


def test_service_with_store_concurrent_limit_is_atomic(store):
    _ensure_datasets(store, "ds-race")
    provider = SlowProvider()
    svc = AIService(provider, question_limit=3, store=store)
    ctx = _ctx()

    def ask(i):
        try:
            return svc.ask("conv-race", f"question {i}", ctx, dataset_id="ds-race")
        except QuestionLimitExceeded as exc:
            return exc

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(ask, range(6)))

    successes = [r for r in results if not isinstance(r, QuestionLimitExceeded)]
    errors = [r for r in results if isinstance(r, QuestionLimitExceeded)]
    assert len(successes) == 3
    assert len(errors) == 3
    assert provider.calls == 3
    assert svc.remaining("conv-race") == 0
    assert store.get_conversation("conv-race")["question_count"] == 3
    assert len(store.list_questions("conv-race")) == 3


# ---------------------------------------------------------------------------
# API end-to-end against PostgreSQL
# ---------------------------------------------------------------------------


def test_api_with_postgres_store_persists_datasets_and_questions(pg_store):
    from fastapi.testclient import TestClient

    from company.api.app import create_app

    raw_rows = len(generate_demo_frame(seed=42))
    app = create_app(store=pg_store, question_limit=2)
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200

        r = client.post("/api/datasets/demo", json={"seed": 42, "name": "pg-demo"})
        assert r.status_code == 201, r.text
        ds = r.json()
        did = ds["id"]
        assert ds["row_count"] == raw_rows

        detail_resp = client.get(f"/api/datasets/{did}")
        assert detail_resp.status_code == 200
        payload = detail_resp.json()
        assert payload["summary"]["row_count"] == raw_rows
        assert len(payload["charts"]) >= 1
        assert len(payload["profile"]["columns"]) == 8
        assert len(payload["cleaning_log"]) >= 1

        stored = pg_store.get(did)
        assert stored is not None
        assert len(stored.frame) == raw_rows
        assert stored.name == "pg-demo"

        conv = "pg-conv-1"
        r0 = client.post(
            f"/api/datasets/{did}/questions",
            json={"conversation_id": conv, "question": DEFAULT_QUESTION},
        )
        assert r0.status_code == 200, r0.text
        b0 = r0.json()
        assert b0["is_default"] is True
        assert b0["question_count"] == 0
        assert b0["remaining"] == 2

        for i in (1, 2):
            ri = client.post(
                f"/api/datasets/{did}/questions",
                json={"conversation_id": conv, "question": f"How many rows are there? ({i})"},
            )
            assert ri.status_code == 200, ri.text
            bi = ri.json()
            assert bi["question_count"] == i
            assert bi["remaining"] == 2 - i

        over = client.post(
            f"/api/datasets/{did}/questions",
            json={"conversation_id": conv, "question": "How many rows are there? (3)"},
        )
        assert over.status_code == 429
        err = over.json()
        assert err["limit"] == 2 and err["question_count"] == 2

        conv_row = pg_store.get_conversation(conv)
        assert conv_row is not None
        assert conv_row["question_count"] == 2
        assert conv_row["question_limit"] == 2
        assert conv_row["dataset_id"] == did
        assert len(pg_store.list_questions(conv)) == 3

    # Fresh app + fresh PostgresStore instance: dataset and quota persist
    from company.db.store import PostgresStore

    app2 = create_app(store=PostgresStore(pg_store.dsn), question_limit=2)
    with TestClient(app2) as client2:
        assert client2.get(f"/api/datasets/{did}").status_code == 200
        listing = client2.get("/api/datasets").json()["datasets"]
        assert did in [d["id"] for d in listing]

        again = client2.post(
            f"/api/datasets/{did}/questions",
            json={"conversation_id": conv, "question": "another question"},
        )
        assert again.status_code == 429

        fresh = client2.post(
            f"/api/datasets/{did}/questions",
            json={"conversation_id": "pg-conv-2", "question": "How many rows are there?"},
        )
        assert fresh.status_code == 200
        fb = fresh.json()
        assert fb["question_count"] == 1
        assert fb["remaining"] == 1
