"""Tests for the company CLI entry points."""

import subprocess
import sys

import pandas as pd
from company.cli.main import main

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


def _run_main(argv):
    try:
        return main(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 1


def test_main_demo_writes_csv(tmp_path):
    out = tmp_path / "demo.csv"
    rc = _run_main(["demo", "--seed", "42", "--out", str(out)])
    assert rc == 0
    assert out.exists() and out.stat().st_size > 0
    df = pd.read_csv(out)
    assert list(df.columns) == DEMO_COLUMNS
    assert 250 <= len(df) <= 400


def test_main_run_reads_csv(tmp_path, capsys):
    csv_path = tmp_path / "small.csv"
    pd.DataFrame(
        {
            "region": ["North", "South", "North"],
            "units": [1, 2, 3],
            "revenue": [10.0, 20.0, 30.0],
        }
    ).to_csv(csv_path, index=False)
    rc = _run_main(["run", "--path", str(csv_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert out.strip()
    assert "Traceback" not in out


def test_main_missing_input_returns_nonzero(tmp_path):
    rc = _run_main(["run", "--path", str(tmp_path / "missing.csv")])
    assert rc != 0


def test_serve_help_lists_options(capsys):
    rc = _run_main(["serve", "--help"])
    out = capsys.readouterr().out
    assert rc == 0
    for flag in ("--port", "--host", "--question-limit"):
        assert flag in out


def test_python_m_company_demo_subprocess(tmp_path):
    out = tmp_path / "sub.csv"
    proc = subprocess.run(
        [sys.executable, "-m", "company", "demo", "--seed", "42", "--out", str(out)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.exists()
    df = pd.read_csv(out)
    assert list(df.columns) == DEMO_COLUMNS
    assert len(df) >= 250


def test_python_m_company_run_subprocess(tmp_path):
    csv_path = tmp_path / "small.csv"
    pd.DataFrame(
        {"region": ["A", "B", "A"], "units": [2, 4, 6], "revenue": [5.0, 6.0, 7.0]}
    ).to_csv(csv_path, index=False)
    proc = subprocess.run(
        [sys.executable, "-m", "company", "run", "--path", str(csv_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip()
