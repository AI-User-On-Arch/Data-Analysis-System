"""FastAPI application for the Data Analysis System."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from company import __version__
from company.ai.provider import AIContext, AIProvider
from company.ai.service import (
    DEFAULT_QUESTION,
    DEFAULT_QUESTION_LIMIT,
    AIService,
    QuestionLimitExceeded,
)
from company.ai.stub import StubAIProvider
from company.analyze.analyzer import AnalysisResult, analyze
from company.api.accounts import parse_accounts
from company.api.dashboards import build_dashboards, dashboards_for_role
from company.api.narrative import build_insight_items, build_key_values, enrich_dashboards
from company.api.quality_charts import build_quality_chart_specs
from company.api.serialization import to_jsonable
from company.api.storage import (
    ConversationNotFoundError,
    DatasetNotFoundError,
    DatasetRecord,
    InMemoryStore,
    Storage,
)
from company.api.takeaways import enrich_charts
from company.charts.renderer import render_charts
from company.clean.cleaner import CleaningAction, clean_frame
from company.ingest.reader import IngestResult, from_frame, read_file, read_upload
from company.profile.profiler import DataProfile, profile_frame
from company.sample_data.generator import generate_demo_frame

_MAX_UPLOAD_BYTES = 20 * 1024 * 1024


class DemoRequest(BaseModel):
    seed: int | None = 42
    name: str | None = None


class IngestRequest(BaseModel):
    path: str
    name: str | None = None


class QuestionRequest(BaseModel):
    conversation_id: str | None = None
    question: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_dataset_name(filename: str, fallback: str) -> str:
    """Filename stem (without directory), or *fallback* when the stem is blank."""
    path = Path(filename)
    candidate = (path.stem or path.name or "").strip()
    return candidate or fallback


def _run_pipeline(
    ingest: IngestResult,
) -> tuple[DataProfile, list[CleaningAction], pd.DataFrame, AnalysisResult, list[dict[str, Any]]]:
    profile = profile_frame(ingest.frame)
    clean_result = clean_frame(ingest.frame)
    cleaned = clean_result.frame
    analysis = analyze(cleaned)
    quality_specs = build_quality_chart_specs(
        profile, list(clean_result.actions), start_index=len(analysis.chart_specs) + 1
    )
    if quality_specs:
        analysis = AnalysisResult(
            key_values=analysis.key_values,
            chart_specs=[*analysis.chart_specs, *quality_specs],
            insights=analysis.insights,
            summary_stats=analysis.summary_stats,
        )
    charts = render_charts(cleaned, analysis.chart_specs)
    return profile, list(clean_result.actions), cleaned, analysis, list(charts)


def _build_record(ingest: IngestResult, name: str, account_id: str = "user1") -> DatasetRecord:
    profile, cleaning_actions, cleaned, analysis, charts = _run_pipeline(ingest)
    return DatasetRecord(
        id=uuid.uuid4().hex,
        name=name,
        created_at=_now_iso(),
        frame=ingest.frame,
        ingest=ingest,
        profile=profile,
        clean=cleaning_actions,
        clean_frame=cleaned,
        analysis=analysis,
        charts=charts,
        account_id=account_id,
    )


def _summary(record: DatasetRecord, question_limit: int) -> dict[str, Any]:
    return {
        "id": record.id,
        "name": record.name,
        "created_at": record.created_at,
        "row_count": to_jsonable(record.profile.row_count),
        "column_count": to_jsonable(record.profile.column_count),
        "chart_count": len(record.charts),
        "question_limit": int(question_limit),
    }


def _clean_action_dict(action: CleaningAction) -> dict[str, Any]:
    return {
        "rule": to_jsonable(getattr(action, "rule", None)),
        "column": to_jsonable(getattr(action, "column", None)),
        "rows_affected": to_jsonable(getattr(action, "rows_affected", 0)),
        "detail": to_jsonable(getattr(action, "detail", "")),
    }


def _dashboard_payload(
    record: DatasetRecord,
    question_limit: int,
    role: str = "ceo",
) -> dict[str, Any]:
    profile = record.profile
    rows_removed = max(int(len(record.frame)) - int(len(record.clean_frame)), 0)

    key_values = build_key_values(record, rows_removed)
    insights_text = [str(text) for text in (record.analysis.insights or [])]
    charts = enrich_charts(record)
    payload = {
        "id": record.id,
        "name": record.name,
        "created_at": record.created_at,
        "summary": {
            "row_count": to_jsonable(profile.row_count),
            "column_count": to_jsonable(profile.column_count),
            "duplicate_rows": to_jsonable(profile.duplicate_rows),
            "rows_removed_by_cleaning": rows_removed,
            "chart_count": len(charts),
        },
        "key_values": key_values,
        "charts": charts,
        "dashboards": enrich_dashboards(
            dashboards_for_role(
                build_dashboards(charts, list(getattr(record.analysis, "chart_specs", []) or [])),
                role,
            ),
            record,
            key_values,
            rows_removed,
        ),
        "insights": to_jsonable(insights_text),
        "insight_items": build_insight_items(insights_text),
        "profile": {
            "row_count": to_jsonable(profile.row_count),
            "column_count": to_jsonable(profile.column_count),
            "duplicate_rows": to_jsonable(profile.duplicate_rows),
            "columns": [to_jsonable(column) for column in profile.columns],
        },
        "cleaning_log": [_clean_action_dict(action) for action in record.clean],
        "ai": {
            "default_question": DEFAULT_QUESTION,
            "question_limit": int(question_limit),
        },
    }
    return to_jsonable(payload)


def _env_question_limit() -> int:
    """Read COMPANY_QUESTION_LIMIT (positive integer) or fall back to 5."""
    raw = os.environ.get("COMPANY_QUESTION_LIMIT")
    if raw is None:
        return DEFAULT_QUESTION_LIMIT
    text = raw.strip()
    try:
        value = int(text)
    except ValueError as exc:
        raise ValueError(f"COMPANY_QUESTION_LIMIT must be a positive integer, got {raw!r}") from exc
    if value <= 0:
        raise ValueError(f"COMPANY_QUESTION_LIMIT must be a positive integer, got {raw!r}")
    return value


def _default_store() -> Storage:
    """Pick the store from env: COMPANY_STORE=memory -> in-memory, else Postgres."""
    if os.environ.get("COMPANY_STORE", "").strip().lower() == "memory":
        return InMemoryStore()
    from company.db.store import PostgresStore

    return PostgresStore()


def _dashboard_dir() -> Path:
    """Built dashboard directory (env override, else <repo>/dashboard/dist)."""
    configured = os.environ.get("COMPANY_DASHBOARD_DIR")
    if configured and configured.strip():
        return Path(configured.strip())
    return Path(__file__).resolve().parents[3] / "dashboard" / "dist"


def create_app(
    *,
    question_limit: int | None = None,
    store: Storage | None = None,
    provider: AIProvider | None = None,
) -> FastAPI:
    limit = _env_question_limit() if question_limit is None else int(question_limit)
    if limit <= 0:
        raise ValueError(f"COMPANY_QUESTION_LIMIT must be a positive integer, got {limit!r}")
    accounts = parse_accounts(os.environ.get("COMPANY_ACCOUNTS"))
    account_ids = {account["id"] for account in accounts}
    account_roles = {account["id"]: account["role"] for account in accounts}
    default_account = accounts[0]["id"]
    store = store if store is not None else _default_store()
    provider = provider if provider is not None else StubAIProvider()
    service = AIService(provider, question_limit=limit, store=store)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        ensure_schema = getattr(store, "ensure_schema", None)
        if callable(ensure_schema):
            ensure_schema()
        yield

    app = FastAPI(title="company", version=__version__, lifespan=lifespan)
    app.state.store = store
    app.state.service = service
    app.state.provider = provider
    app.state.question_limit = limit
    app.state.accounts = accounts
    app.state.default_account = default_account

    def resolve_account(
        x_company_account: str | None = Header(default=None, alias="X-COMPANY-ACCOUNT"),
    ) -> str:
        if x_company_account is None or not x_company_account.strip():
            return default_account
        candidate = x_company_account.strip()
        if candidate not in account_ids:
            raise HTTPException(status_code=400, detail="unknown account")
        return candidate

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/accounts")
    def list_accounts() -> dict[str, Any]:
        return {"accounts": [dict(account) for account in accounts]}

    @app.post("/api/datasets/demo", status_code=201)
    def create_demo_dataset(
        body: DemoRequest | None = None,
        account: str = Depends(resolve_account),
    ) -> dict[str, Any]:
        seed = 42 if body is None or body.seed is None else int(body.seed)
        name = "demo"
        if body is not None and body.name is not None and body.name.strip():
            name = body.name.strip()
        try:
            frame = generate_demo_frame(seed=seed)
            ingest = from_frame(frame, "sample_data:demo", filename="generated", format="generated")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        record = _build_record(ingest, name, account_id=account)
        store.add(record)
        return _summary(record, limit)

    @app.post("/api/datasets/ingest", status_code=201)
    def ingest_dataset(
        body: IngestRequest,
        account: str = Depends(resolve_account),
    ) -> dict[str, Any]:
        path = body.path
        if not path or not path.strip():
            raise HTTPException(status_code=400, detail="path must not be blank")
        try:
            ingest = read_file(path)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        name = _default_dataset_name(ingest.filename, "dataset")
        if body.name is not None and body.name.strip():
            name = body.name.strip()
        record = _build_record(ingest, name, account_id=account)
        store.add(record)
        return _summary(record, limit)

    @app.post("/api/datasets/upload", status_code=201)
    async def upload_dataset(
        file: UploadFile = File(...),
        name: str | None = Form(None),
        account: str = Depends(resolve_account),
    ) -> dict[str, Any]:
        filename = (file.filename or "").strip()
        if not filename:
            raise HTTPException(
                status_code=400,
                detail="file must have a filename; supported formats: .csv, .tsv, .xlsx, .xlsm",
            )
        data = await file.read(_MAX_UPLOAD_BYTES + 1)
        await file.close()
        if len(data) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="uploaded file is too large (limit 20 MB)",
            )
        if not data:
            raise HTTPException(status_code=400, detail="uploaded file is empty")
        try:
            ingest = read_upload(data, filename)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        dataset_name = _default_dataset_name(ingest.filename, "upload")
        if name is not None and name.strip():
            dataset_name = name.strip()
        record = _build_record(ingest, dataset_name, account_id=account)
        store.add(record)
        return _summary(record, limit)

    @app.get("/api/datasets")
    def list_datasets(account: str = Depends(resolve_account)) -> dict[str, Any]:
        return {
            "datasets": [_summary(record, limit) for record in store.list_all(account_id=account)]
        }

    @app.get("/api/datasets/{dataset_id}")
    def get_dataset(
        dataset_id: str,
        account: str = Depends(resolve_account),
    ) -> dict[str, Any]:
        record = store.get(dataset_id, account_id=account)
        if record is None:
            raise HTTPException(status_code=404, detail="dataset not found")
        role = account_roles.get(account, "ceo")
        return _dashboard_payload(record, limit, role=role)

    @app.post("/api/datasets/{dataset_id}/questions")
    def ask_question(
        dataset_id: str,
        body: QuestionRequest,
        account: str = Depends(resolve_account),
    ) -> Any:
        record = store.get(dataset_id, account_id=account)
        if record is None:
            raise HTTPException(status_code=404, detail="dataset not found")
        conversation_id = body.conversation_id or uuid.uuid4().hex
        question = body.question
        is_default = question.strip() == DEFAULT_QUESTION
        context = AIContext(
            dataset_name=record.name,
            frame=record.clean_frame,
            analysis=record.analysis,
        )
        try:
            answer = service.ask(
                conversation_id,
                question,
                context,
                is_default=is_default,
                dataset_id=dataset_id,
                account_id=account,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except DatasetNotFoundError as exc:
            raise HTTPException(status_code=404, detail="dataset not found") from exc
        except ConversationNotFoundError as exc:
            raise HTTPException(status_code=404, detail="conversation not found") from exc
        except QuestionLimitExceeded as exc:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "question limit reached",
                    "limit": int(exc.limit),
                    "question_count": int(exc.count),
                },
            )
        return {
            "conversation_id": conversation_id,
            "question": question,
            "answer": answer.answer,
            "sources": list(answer.sources),
            "grounded": bool(answer.grounded),
            "question_count": int(answer.question_count),
            "question_limit": int(answer.question_limit),
            "remaining": int(answer.remaining),
            "is_default": bool(is_default),
        }

    # Serve the built dashboard at "/" AFTER the API routes (one service on 8020).
    dashboard_dir = _dashboard_dir()
    if (dashboard_dir / "index.html").is_file():
        app.mount(
            "/",
            StaticFiles(directory=str(dashboard_dir), html=True),
            name="dashboard",
        )
    else:

        @app.get("/")
        def dashboard_not_built() -> JSONResponse:
            return JSONResponse(
                status_code=404,
                content={
                    "detail": "dashboard not built",
                    "hint": (
                        "Build the dashboard (npm run build in dashboard/) or set "
                        f"COMPANY_DASHBOARD_DIR so that {dashboard_dir / 'index.html'} exists."
                    ),
                },
            )

    return app


app = create_app()
