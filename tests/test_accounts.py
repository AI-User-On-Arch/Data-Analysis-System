"""Tests for named accounts, per-account scoping and question-limit config."""

import os

import pytest
from fastapi.testclient import TestClient

from company.ai.service import DEFAULT_QUESTION
from company.api.app import create_app
from company.api.storage import InMemoryStore
from company.sample_data.generator import write_demo_csv

DEFAULT_ACCOUNTS = [
    {"id": "user1", "role": "ceo", "role_label": "CEO"},
    {"id": "user2", "role": "leader", "role_label": "Leader"},
    {"id": "user3", "role": "leader", "role_label": "Leader"},
    {"id": "user4", "role": "data_analyst", "role_label": "Data Analyst"},
    {"id": "user5", "role": "data_analyst", "role_label": "Data Analyst"},
]


def _h(account=None):
    return {"X-COMPANY-ACCOUNT": account} if account else {}


def _demo(client, account=None, *, name="demo", seed=42):
    r = client.post(
        "/api/datasets/demo",
        json={"seed": seed, "name": name},
        headers=_h(account),
    )
    assert r.status_code == 201, r.text
    return r.json()


def _ask(client, dataset_id, account, *, question, conversation_id=None):
    return client.post(
        f"/api/datasets/{dataset_id}/questions",
        headers=_h(account),
        json={"conversation_id": conversation_id, "question": question},
    )


def _dataset_ids(client, account=None):
    r = client.get("/api/datasets", headers=_h(account))
    assert r.status_code == 200, r.text
    return [item["id"] for item in r.json()["datasets"]]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    with TestClient(create_app(store=InMemoryStore())) as c:
        yield c


# ---------------------------------------------------------------------------
# accounts config
# ---------------------------------------------------------------------------


def test_default_accounts_list(client):
    r = client.get("/api/accounts")
    assert r.status_code == 200
    assert r.json() == {"accounts": DEFAULT_ACCOUNTS}


def test_custom_accounts_env(monkeypatch):
    monkeypatch.setenv("COMPANY_ACCOUNTS", "alice:ceo,bob:leader,carol:data_analyst")
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    with TestClient(create_app(store=InMemoryStore())) as c:
        r = c.get("/api/accounts")
        assert r.status_code == 200
        assert r.json()["accounts"] == [
            {"id": "alice", "role": "ceo", "role_label": "CEO"},
            {"id": "bob", "role": "leader", "role_label": "Leader"},
            {"id": "carol", "role": "data_analyst", "role_label": "Data Analyst"},
        ]
        # missing header uses the first configured account
        ds = _demo(c, None, name="alice-demo")
        assert ds["id"] in _dataset_ids(c)
        assert ds["id"] not in _dataset_ids(c, "bob")


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "a:ceo,a:leader",
        "a:boss",
        "a:admin",
        "a:worker",
        "a",
        "a:",
        ":ceo",
        "a:ceo,,b:leader",
        "a:ceo,",
    ],
)
def test_invalid_accounts_env_raises_value_error(monkeypatch, value):
    monkeypatch.setenv("COMPANY_ACCOUNTS", value)
    with pytest.raises(ValueError):
        create_app(store=InMemoryStore())


# ---------------------------------------------------------------------------
# question limit config
# ---------------------------------------------------------------------------


def test_question_limit_env_applies_to_api(monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.setenv("COMPANY_QUESTION_LIMIT", "3")
    with TestClient(create_app(store=InMemoryStore())) as c:
        ds = _demo(c)
        assert ds["question_limit"] == 3
        conv = "env-limit-conv"
        r0 = _ask(c, ds["id"], None, question=DEFAULT_QUESTION, conversation_id=conv)
        assert r0.status_code == 200
        b0 = r0.json()
        assert b0["question_limit"] == 3 and b0["question_count"] == 0 and b0["remaining"] == 3

        for i in range(1, 4):
            ri = _ask(
                c, ds["id"], None, question=f"How many rows are there? ({i})", conversation_id=conv
            )
            assert ri.status_code == 200, ri.text
            bi = ri.json()
            assert bi["question_count"] == i and bi["remaining"] == 3 - i

        over = _ask(c, ds["id"], None, question="fourth question?", conversation_id=conv)
        assert over.status_code == 429
        err = over.json()
        assert err["limit"] == 3 and err["question_count"] == 3


def test_question_limit_explicit_arg_wins_over_env(monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.setenv("COMPANY_QUESTION_LIMIT", "9")
    with TestClient(create_app(store=InMemoryStore(), question_limit=2)) as c:
        ds = _demo(c)
        assert ds["question_limit"] == 2
        conv = "arg-wins"
        for i in (1, 2):
            r = _ask(c, ds["id"], None, question=f"How many rows? ({i})", conversation_id=conv)
            assert r.status_code == 200
            assert r.json()["question_limit"] == 2
        over = _ask(c, ds["id"], None, question="third?", conversation_id=conv)
        assert over.status_code == 429
        assert over.json()["limit"] == 2


@pytest.mark.parametrize("value", ["abc", "0", "-1", "1.5"])
def test_invalid_question_limit_env_raises_value_error(monkeypatch, value):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.setenv("COMPANY_QUESTION_LIMIT", value)
    with pytest.raises(ValueError):
        create_app(store=InMemoryStore())


# ---------------------------------------------------------------------------
# data scoping (InMemoryStore)
# ---------------------------------------------------------------------------


def test_unknown_account_header_returns_400(client):
    ds = _demo(client, "user1")
    ghost = {"X-COMPANY-ACCOUNT": "ghost"}
    calls = [
        client.get("/api/datasets", headers=ghost),
        client.post("/api/datasets/demo", json={"seed": 42, "name": "x"}, headers=ghost),
        client.get(f"/api/datasets/{ds['id']}", headers=ghost),
        client.post(
            f"/api/datasets/{ds['id']}/questions",
            headers=ghost,
            json={"conversation_id": None, "question": "How many rows are there?"},
        ),
    ]
    for r in calls:
        assert r.status_code == 400, (r.request.url, r.status_code, r.text)
        assert r.json() == {"detail": "unknown account"}


def test_dataset_listing_and_assignment_per_account(client):
    d1 = _demo(client, "user1", name="one")
    d2 = _demo(client, "user2", name="two")
    d_default = _demo(client, None, name="default")

    default_ids = _dataset_ids(client)
    assert set(default_ids) == {d1["id"], d_default["id"]}
    assert _dataset_ids(client, "user1") == default_ids
    assert _dataset_ids(client, "user2") == [d2["id"]]
    assert _dataset_ids(client, "user3") == []
    assert client.get("/api/datasets", headers=_h("user6")).status_code == 400


def test_ingest_assigns_active_account(client, tmp_path):
    path = tmp_path / "small.csv"
    write_demo_csv(path, seed=42)
    r = client.post(
        "/api/datasets/ingest",
        headers=_h("user2"),
        json={"path": str(path), "name": "csv2"},
    )
    assert r.status_code == 201, r.text
    did = r.json()["id"]
    assert _dataset_ids(client, "user2") == [did]
    assert did not in _dataset_ids(client, "user1")


def test_cross_account_dataset_and_questions_return_404(client):
    ds = _demo(client, "user1", name="secret")
    assert client.get(f"/api/datasets/{ds['id']}", headers=_h("user2")).status_code == 404
    r = _ask(
        client,
        ds["id"],
        "user2",
        question="How many rows are there?",
        conversation_id="user2-conv",
    )
    assert r.status_code == 404
    assert client.get(f"/api/datasets/{ds['id']}", headers=_h("user1")).status_code == 200


def test_conversation_ownership_by_account_and_dataset(client):
    ds1 = _demo(client, "user1", name="one")
    ds2 = _demo(client, "user1", name="two")
    ds_other = _demo(client, "user2", name="other")
    conv = "conv-owned-1"

    ok = _ask(
        client, ds1["id"], "user1", question="How many rows are there?", conversation_id=conv
    )
    assert ok.status_code == 200
    assert ok.json()["question_count"] == 1

    # same conversation id under another account -> 404
    cross_account = _ask(
        client, ds_other["id"], "user2", question="How many rows are there?", conversation_id=conv
    )
    assert cross_account.status_code == 404

    # same conversation id on another dataset of the same account -> 404
    cross_dataset = _ask(
        client, ds2["id"], "user1", question="How many rows are there?", conversation_id=conv
    )
    assert cross_dataset.status_code == 404

    # original owner/dataset still works and keeps its count
    again = _ask(
        client, ds1["id"], "user1", question="How many rows are there?", conversation_id=conv
    )
    assert again.status_code == 200
    assert again.json()["question_count"] == 2


def test_question_limit_unchanged_with_accounts(client):
    ds = _demo(client, "user2", name="limits")
    conv = "user2-limit-conv"

    for _ in range(2):
        r = _ask(client, ds["id"], "user2", question=DEFAULT_QUESTION, conversation_id=conv)
        assert r.status_code == 200
        b = r.json()
        assert b["is_default"] is True
        assert b["question_count"] == 0
        assert b["remaining"] == 5

    for i in range(1, 6):
        r = _ask(
            client,
            ds["id"],
            "user2",
            question=f"How many rows are there? ({i})",
            conversation_id=conv,
        )
        assert r.status_code == 200, r.text
        b = r.json()
        assert b["question_count"] == i
        assert b["remaining"] == 5 - i

    over = _ask(client, ds["id"], "user2", question="sixth?", conversation_id=conv)
    assert over.status_code == 429
    err = over.json()
    assert err["limit"] == 5 and err["question_count"] == 5

    # another conversation (different account's dataset) keeps its own full quota
    ds2 = _demo(client, "user1", name="limits2")
    fresh = _ask(
        client,
        ds2["id"],
        "user1",
        question="How many rows are there?",
        conversation_id="fresh",
    )
    assert fresh.status_code == 200
    assert fresh.json()["question_count"] == 1
    assert fresh.json()["remaining"] == 4


# ---------------------------------------------------------------------------
# PostgreSQL scoping + migration 002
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


def test_postgres_accounts_scoping_and_persistence(pg_store, monkeypatch):
    monkeypatch.delenv("COMPANY_ACCOUNTS", raising=False)
    monkeypatch.delenv("COMPANY_QUESTION_LIMIT", raising=False)
    with TestClient(create_app(store=pg_store)) as c:
        assert c.get("/api/accounts").json() == {"accounts": DEFAULT_ACCOUNTS}

        d1 = _demo(c, "user1", name="pg-one")
        d2 = _demo(c, "user2", name="pg-two")
        assert _dataset_ids(c, "user1") == [d1["id"]]
        assert _dataset_ids(c, "user2") == [d2["id"]]
        assert _dataset_ids(c, "user3") == []
        assert c.get("/api/datasets", headers=_h("user6")).status_code == 400

        assert c.get(f"/api/datasets/{d1['id']}", headers=_h("user2")).status_code == 404
        assert c.get(f"/api/datasets/{d2['id']}", headers=_h("user1")).status_code == 404
        assert (
            _ask(c, d1["id"], "user2", question="How many rows are there?", conversation_id="x")
            .status_code
            == 404
        )

        conv = "pg-limit-conv"
        r0 = _ask(c, d1["id"], "user1", question=DEFAULT_QUESTION, conversation_id=conv)
        assert r0.status_code == 200
        b0 = r0.json()
        assert b0["is_default"] is True and b0["question_count"] == 0 and b0["remaining"] == 5

        for i in range(1, 6):
            ri = _ask(
                c,
                d1["id"],
                "user1",
                question=f"How many rows are there? ({i})",
                conversation_id=conv,
            )
            assert ri.status_code == 200, ri.text
            bi = ri.json()
            assert bi["question_count"] == i and bi["remaining"] == 5 - i

        over = _ask(c, d1["id"], "user1", question="sixth?", conversation_id=conv)
        assert over.status_code == 429
        err = over.json()
        assert err["limit"] == 5 and err["question_count"] == 5

        # same conversation id on another dataset of the same account -> 404
        d1b = _demo(c, "user1", name="pg-one-b")
        cross_ds = _ask(
            c, d1b["id"], "user1", question="How many rows are there?", conversation_id=conv
        )
        assert cross_ds.status_code == 404

        # unknown account -> 400
        r = c.get("/api/datasets", headers={"X-COMPANY-ACCOUNT": "ghost"})
        assert r.status_code == 400 and r.json() == {"detail": "unknown account"}

    import psycopg

    dsn = pg_store.dsn
    with psycopg.connect(dsn) as conn:
        ds_rows = conn.execute(
            "SELECT id, account_id FROM datasets ORDER BY account_id"
        ).fetchall()
        conv_rows = conn.execute(
            "SELECT id, account_id, dataset_id, question_count, question_limit "
            "FROM conversations"
        ).fetchall()
        q_rows = conn.execute(
            "SELECT conversation_id, account_id, is_default FROM questions"
        ).fetchall()
    assert sorted((r[0], r[1]) for r in ds_rows) == sorted(
        [(d1["id"], "user1"), (d2["id"], "user2"), (d1b["id"], "user1")]
    )
    assert conv_rows == [(conv, "user1", d1["id"], 5, 5)]
    assert len(q_rows) == 6
    assert all(row[1] == "user1" for row in q_rows)
    assert sum(1 for row in q_rows if row[2]) == 1  # one default question

    # fresh store/client: scoping and quota persist
    from company.db.store import PostgresStore

    with TestClient(create_app(store=PostgresStore(dsn))) as c2:
        assert c2.get(f"/api/datasets/{d1['id']}", headers=_h("user2")).status_code == 404
        again = _ask(c2, d1["id"], "user1", question="seventh?", conversation_id=conv)
        assert again.status_code == 429


def test_postgres_migration_002_adds_account_id_and_backfills(pg_store):
    import psycopg

    dsn = pg_store.dsn
    with psycopg.connect(dsn) as conn:
        for table in ("datasets", "conversations", "questions"):
            row = conn.execute(
                "SELECT column_name, is_nullable, column_default "
                "FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = %s "
                "AND column_name = 'account_id'",
                (table,),
            ).fetchone()
            assert row is not None, f"{table} missing account_id"
            assert row[0] == "account_id"
            assert row[1] == "NO"
            assert row[2] == "'user1'::text"

        # migration SQL is idempotent
        from company.db.migrate import ensure_schema

        ensure_schema(dsn)
        ensure_schema(dsn)

        # backfill existing rows written before migration on a scratch schema
        schema = "mig002_check"
        conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET search_path TO {schema}")
        for sql_name in ("001_init.sql", "002_accounts.sql"):
            from pathlib import Path

            sql_path = Path(__file__).resolve().parents[1] / "src" / "company" / "db" / sql_name
            sql_text = sql_path.read_text(encoding="utf-8")
            statements = [part.strip() for part in sql_text.split(";") if part.strip()]
            if sql_name == "001_init.sql":
                for stmt in statements:
                    conn.execute(stmt)
                # rows created before account_id exists
                conn.execute(
                    "INSERT INTO datasets (id, name, created_at) VALUES "
                    "('legacy-ds', 'legacy', now())"
                )
                conn.execute(
                    "INSERT INTO conversations "
                    "(id, dataset_id, question_limit, question_count, created_at) "
                    "VALUES ('legacy-conv', 'legacy-ds', 5, 1, now())"
                )
                conn.execute(
                    "INSERT INTO questions "
                    "(conversation_id, dataset_id, question, answer, sources, "
                    "grounded, is_default, created_at) "
                    "VALUES ('legacy-conv', 'legacy-ds', 'q', 'a', '[]'::jsonb, "
                    "true, false, now())"
                )
            else:
                for stmt in statements:
                    conn.execute(stmt)
        assert conn.execute(
            "SELECT account_id FROM datasets WHERE id = 'legacy-ds'"
        ).fetchone()[0] == "user1"
        assert conn.execute(
            "SELECT account_id FROM conversations WHERE id = 'legacy-conv'"
        ).fetchone()[0] == "user1"
        assert conn.execute(
            "SELECT account_id FROM questions WHERE conversation_id = 'legacy-conv'"
        ).fetchone()[0] == "user1"
        conn.rollback()
        conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        conn.commit()
