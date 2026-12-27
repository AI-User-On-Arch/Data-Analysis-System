"""Apply the plain-SQL schema migrations to PostgreSQL."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg

DEFAULT_DATABASE_URL = "postgresql://company:company@localhost:5434/company"
MIGRATIONS_DIR = Path(__file__).resolve().parent
MIGRATION_FILES = ("001_init.sql", "002_accounts.sql")
# Legacy single-file reference (first migration).
MIGRATION_FILE = MIGRATIONS_DIR / MIGRATION_FILES[0]


def database_url() -> str:
    """Resolve the database URL from DATABASE_URL or the local default."""
    value = os.environ.get("DATABASE_URL")
    if value and value.strip():
        return value.strip()
    return DEFAULT_DATABASE_URL


def migration_files() -> list[Path]:
    """All migration files in application order."""
    return [MIGRATIONS_DIR / name for name in MIGRATION_FILES]


def migration_sql(path: str | Path | None = None) -> str:
    """Read one migration file, or all migrations concatenated in order."""
    if path is not None:
        return Path(path).read_text(encoding="utf-8")
    return "\n".join(item.read_text(encoding="utf-8") for item in migration_files())


def apply_migrations(conn: psycopg.Connection) -> int:
    """Execute every statement of every migration idempotently, in order."""
    count = 0
    with conn.cursor() as cur:
        for path in migration_files():
            sql = path.read_text(encoding="utf-8")
            for statement in (part.strip() for part in sql.split(";")):
                if not statement:
                    continue
                cur.execute(statement)
                count += 1
    return count


def ensure_schema(dsn: str | None = None) -> None:
    """Connect to PostgreSQL and apply all idempotent schema migrations."""
    url = dsn or database_url()
    with psycopg.connect(url) as conn:
        apply_migrations(conn)
