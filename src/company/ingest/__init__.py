"""Data ingestion: read files into frames with schema metadata."""

from company.ingest.reader import IngestResult, from_frame, read_file

__all__ = ["IngestResult", "from_frame", "read_file"]
