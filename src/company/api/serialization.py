"""Convert numpy/pandas/plotly/dataclass values into strict JSON-safe values."""

from __future__ import annotations

import dataclasses
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from company.analyze.analyzer import AnalysisResult, ChartSpec, KeyValue
from company.clean.cleaner import CleaningAction
from company.ingest.reader import IngestResult
from company.profile.profiler import ColumnProfile, DataProfile

if TYPE_CHECKING:
    from company.api.storage import DatasetRecord


def to_jsonable(value: Any) -> Any:
    """Recursively convert *value* to plain JSON types (NaN/inf become ``None``)."""
    if value is None:
        return None
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, np.generic):
        return to_jsonable(value.item())
    if isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, np.ndarray):
        return [to_jsonable(item) for item in value.tolist()]
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [to_jsonable(item) for item in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: to_jsonable(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    to_json = getattr(value, "to_json", None)
    if callable(to_json):
        try:
            return to_jsonable(json.loads(to_json()))
        except Exception:
            pass
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


# ---------------------------------------------------------------------------
# frame <-> JSONB row lists


def frame_to_rows(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Store a DataFrame as a JSON-safe list of row dicts."""
    records = frame.to_dict(orient="records")
    return to_jsonable(records)


def frame_from_rows(
    rows: list[dict[str, Any]] | None,
    columns: list[str] | None = None,
) -> pd.DataFrame:
    """Rebuild a DataFrame from stored row dicts (optionally fixing column order)."""
    rows = rows if isinstance(rows, list) else []
    if rows:
        frame = pd.DataFrame(rows)
        if columns:
            for name in columns:
                if name not in frame.columns:
                    frame[name] = None
            frame = frame[list(columns)]
        return frame
    return pd.DataFrame(columns=list(columns or []))


# ---------------------------------------------------------------------------
# record dataclass <-> plain dicts


def serialize_record(record: "DatasetRecord") -> dict[str, Any]:
    """Serialize a DatasetRecord into the column payload stored in Postgres."""
    schema = (
        record.ingest.schema
        if record.ingest is not None
        else {str(col): str(dtype) for col, dtype in record.frame.dtypes.items()}
    )
    analysis = to_jsonable(record.analysis)
    return {
        "id": record.id,
        "account_id": getattr(record, "account_id", None) or "user1",
        "name": record.name,
        "created_at": record.created_at,
        "source": record.ingest.source if record.ingest is not None else None,
        "raw_rows": frame_to_rows(record.frame),
        "clean_rows": frame_to_rows(record.clean_frame),
        "columns": to_jsonable(dict(schema)),
        "profile": to_jsonable(record.profile),
        "cleaning_log": to_jsonable(record.clean),
        "analysis": analysis,
        "chart_specs": to_jsonable(record.analysis.chart_specs),
        "charts": to_jsonable(record.charts),
    }


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return default if value is None else int(value)
    except (TypeError, ValueError):
        return default


def profile_from_dict(data: dict[str, Any] | None) -> DataProfile:
    """Rebuild a DataProfile from its JSON dict."""
    data = data if isinstance(data, dict) else {}
    allowed = {field.name for field in dataclasses.fields(ColumnProfile)}
    columns: list[ColumnProfile] = []
    raw_columns = data.get("columns")
    for item in raw_columns if isinstance(raw_columns, list) else []:
        if not isinstance(item, dict):
            continue
        kwargs = {key: value for key, value in item.items() if key in allowed}
        if "name" not in kwargs:
            continue
        try:
            columns.append(ColumnProfile(**kwargs))
        except TypeError:
            continue
    return DataProfile(
        row_count=_as_int(data.get("row_count"), 0),
        column_count=_as_int(data.get("column_count"), len(columns)),
        duplicate_rows=_as_int(data.get("duplicate_rows"), 0),
        columns=columns,
    )


def _chart_specs_from(items: Any) -> list[ChartSpec]:
    spec_fields = {field.name for field in dataclasses.fields(ChartSpec)}
    chart_specs: list[ChartSpec] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        kwargs = {k: v for k, v in item.items() if k in spec_fields}
        if "params" in kwargs and not isinstance(kwargs["params"], dict):
            kwargs["params"] = {}
        try:
            chart_specs.append(ChartSpec(**kwargs))
        except TypeError:
            continue
    return chart_specs


def analysis_from_dict(data: dict[str, Any] | None) -> AnalysisResult:
    """Rebuild an AnalysisResult from its JSON dict."""
    data = data if isinstance(data, dict) else {}
    kv_fields = {field.name for field in dataclasses.fields(KeyValue)}
    key_values: list[KeyValue] = []
    raw_key_values = data.get("key_values")
    for item in raw_key_values if isinstance(raw_key_values, list) else []:
        if not isinstance(item, dict) or "label" not in item:
            continue
        try:
            key_values.append(KeyValue(**{k: v for k, v in item.items() if k in kv_fields}))
        except TypeError:
            continue
    raw_insights = data.get("insights")
    insights = [str(text) for text in raw_insights] if isinstance(raw_insights, list) else []
    summary_stats = data.get("summary_stats")
    return AnalysisResult(
        key_values=key_values,
        chart_specs=_chart_specs_from(data.get("chart_specs")),
        insights=insights,
        summary_stats=dict(summary_stats) if isinstance(summary_stats, dict) else {},
    )


def _filename_from_source(source: str | None) -> str:
    if not source:
        return "generated"
    text = str(source)
    if text.startswith("sample_data:"):
        return text.split(":", 1)[1] or "generated"
    if text.startswith("upload:"):
        name = Path(text.split(":", 1)[1].replace("\\", "/")).name
        return name or "generated"
    name = Path(text).name
    return name or "generated"


def _format_from_source(source: str | None) -> str:
    if not source:
        return "generated"
    text = str(source)
    if text.startswith("sample_data:"):
        return "generated"
    if text.startswith("upload:"):
        text = text.split(":", 1)[1]
    suffix = Path(text).suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix == ".tsv":
        return "tsv"
    if suffix in {".xlsx", ".xlsm"}:
        return "xlsx"
    return "generated"


def record_from_stored(row: dict[str, Any]) -> "DatasetRecord":
    """Rebuild a DatasetRecord from a stored Postgres row dict."""
    from company.api.storage import DatasetRecord

    columns = row.get("columns") or {}
    if not isinstance(columns, dict):
        columns = {}
    # jsonb keys are not ordered, so take the column order from the profile
    # (a JSONB array keeps its element order) and append any extras.
    profile_data = row.get("profile")
    if not isinstance(profile_data, dict):
        profile_data = {}
    profile_columns = profile_data.get("columns")
    if not isinstance(profile_columns, list):
        profile_columns = []
    profile_order = [
        str(item.get("name"))
        for item in profile_columns
        if isinstance(item, dict) and item.get("name") is not None
    ]
    column_names = profile_order + [str(name) for name in columns if str(name) not in profile_order]
    if not column_names:
        raw_rows = row.get("raw_rows")
        if isinstance(raw_rows, list) and raw_rows and isinstance(raw_rows[0], dict):
            column_names = [str(name) for name in raw_rows[0]]

    raw_frame = frame_from_rows(row.get("raw_rows"), column_names)
    clean_frame = frame_from_rows(row.get("clean_rows"), column_names)
    source = row.get("source")
    ingest = IngestResult(
        frame=raw_frame,
        source=source or "postgres",
        filename=_filename_from_source(source),
        format=_format_from_source(source),
        schema={name: str(columns.get(name, "")) for name in column_names},
    )

    cleaning_raw = row.get("cleaning_log")
    cleaning_log = [
        CleaningAction(
            rule=str(item.get("rule", "")),
            column=item.get("column"),
            rows_affected=_as_int(item.get("rows_affected"), 0),
            detail=str(item.get("detail", "")),
        )
        for item in (cleaning_raw if isinstance(cleaning_raw, list) else [])
        if isinstance(item, dict)
    ]

    analysis = analysis_from_dict(row.get("analysis"))
    if not analysis.chart_specs and row.get("chart_specs"):
        analysis = AnalysisResult(
            key_values=analysis.key_values,
            chart_specs=_chart_specs_from(row.get("chart_specs")),
            insights=analysis.insights,
            summary_stats=analysis.summary_stats,
        )
    created_at = row.get("created_at")
    if isinstance(created_at, pd.Timestamp):
        created_at = created_at.to_pydatetime()
    if isinstance(created_at, datetime):
        if created_at.tzinfo is not None:
            created_at = created_at.astimezone(timezone.utc)
        created_at = created_at.isoformat()
    elif created_at is None:
        created_at = ""
    charts_raw = row.get("charts")
    charts = list(charts_raw) if isinstance(charts_raw, list) else []

    return DatasetRecord(
        id=str(row.get("id", "")),
        name=str(row.get("name", "")),
        created_at=str(created_at),
        frame=raw_frame,
        ingest=ingest,
        profile=profile_from_dict(profile_data),
        clean=cleaning_log,
        clean_frame=clean_frame,
        analysis=analysis,
        charts=charts,
        account_id=str(row.get("account_id") or "user1"),
    )
