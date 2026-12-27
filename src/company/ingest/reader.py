"""Read CSV/Excel files or existing frames into a typed IngestResult."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

_CSV_SUFFIXES = {".csv"}
_TSV_SUFFIXES = {".tsv"}
_EXCEL_SUFFIXES = {".xlsx", ".xlsm"}
_UPLOAD_SUFFIXES = _CSV_SUFFIXES | _TSV_SUFFIXES | _EXCEL_SUFFIXES


@dataclass
class IngestResult:
    frame: pd.DataFrame
    source: str
    filename: str
    format: str
    schema: dict[str, str]


def _schema_of(frame: pd.DataFrame) -> dict[str, str]:
    return {str(col): str(dtype) for col, dtype in frame.dtypes.items()}


def _decode_text(data: bytes) -> str:
    """Decode CSV/TSV bytes: UTF-8/UTF-16 (with BOM) first, then latin-1."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            pass
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _clean_filename(filename: str | None) -> str:
    """Basename of an uploaded filename, handling both POSIX and Windows separators."""
    return Path(str(filename or "").strip().replace("\\", "/")).name


def read_file(path: str | Path) -> IngestResult:
    """Read a .csv or .xlsx/.xlsm file into an IngestResult."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"Not a readable file: {file_path}")

    suffix = file_path.suffix.lower()
    try:
        if suffix in _CSV_SUFFIXES:
            data = file_path.read_bytes()
            if not data:
                raise ValueError(f"File is empty: {file_path.name}")
            frame = pd.read_csv(io.StringIO(_decode_text(data)))
            fmt = "csv"
        elif suffix in _EXCEL_SUFFIXES:
            frame = pd.read_excel(file_path, engine="openpyxl")
            fmt = "xlsx"
        else:
            raise ValueError(
                f"Unsupported file format '{suffix or '(none)'}' for {file_path.name}; "
                "supported formats: .csv, .xlsx, .xlsm"
            )
    except ValueError:
        raise
    except Exception as exc:  # unreadable / corrupt file
        raise ValueError(f"Could not read {file_path.name}: {exc}") from exc

    return IngestResult(
        frame=frame,
        source=str(file_path),
        filename=file_path.name,
        format=fmt,
        schema=_schema_of(frame),
    )


def read_upload(data: bytes, filename: str) -> IngestResult:
    """Read uploaded bytes (.csv/.tsv/.xlsx/.xlsm) into an IngestResult."""
    clean_name = _clean_filename(filename)
    if not clean_name:
        raise ValueError("file must have a filename; supported formats: .csv, .tsv, .xlsx, .xlsm")
    suffix = Path(clean_name).suffix.lower()
    if suffix not in _UPLOAD_SUFFIXES:
        raise ValueError(
            f"Unsupported file format '{suffix or '(none)'}' for {clean_name}; "
            "supported formats: .csv, .tsv, .xlsx, .xlsm"
        )
    if not data:
        raise ValueError("Uploaded file is empty.")
    try:
        if suffix in _CSV_SUFFIXES or suffix in _TSV_SUFFIXES:
            text = _decode_text(data)
            frame = pd.read_csv(io.StringIO(text), sep="\t" if suffix in _TSV_SUFFIXES else ",")
            fmt = "tsv" if suffix in _TSV_SUFFIXES else "csv"
        else:
            frame = pd.read_excel(io.BytesIO(data), engine="openpyxl")
            fmt = "xlsx"
    except ValueError:
        raise
    except Exception as exc:  # unreadable / corrupt upload
        raise ValueError(f"Could not read {clean_name}: {exc}") from exc
    return IngestResult(
        frame=frame,
        source=f"upload:{clean_name}",
        filename=clean_name,
        format=fmt,
        schema=_schema_of(frame),
    )


def from_frame(
    frame: pd.DataFrame,
    source: str,
    filename: str = "generated",
    format: str = "generated",
) -> IngestResult:
    """Wrap an in-memory frame as an IngestResult."""
    if not isinstance(frame, pd.DataFrame):
        raise ValueError("frame must be a pandas DataFrame")
    return IngestResult(
        frame=frame.copy(),
        source=str(source),
        filename=str(filename),
        format=format,
        schema=_schema_of(frame),
    )
