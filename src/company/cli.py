"""Command-line interface for company."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from company.api.serialization import to_jsonable


def _cmd_demo(args: argparse.Namespace) -> int:
    from company.sample_data.generator import write_demo_csv

    result = write_demo_csv(args.out, seed=args.seed)
    print(result if result is not None else args.out)
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    from company.analyze.analyzer import analyze
    from company.charts.renderer import render_charts
    from company.clean.cleaner import clean_frame
    from company.ingest.reader import read_file
    from company.profile.profiler import profile_frame

    ingest = read_file(args.path)
    profile = profile_frame(ingest.frame)
    clean_result = clean_frame(ingest.frame)
    analysis = analyze(clean_result.frame)
    charts = render_charts(clean_result.frame, analysis.chart_specs)
    summary: dict[str, Any] = {
        "path": str(args.path),
        "row_count": profile.row_count,
        "column_count": profile.column_count,
        "rows_after_cleaning": len(clean_result.frame),
        "cleaning_actions": len(clean_result.actions),
        "key_value_count": len(analysis.key_values),
        "chart_ids": [chart.get("id") for chart in charts],
        "charts": [{"id": chart.get("id"), "title": chart.get("title")} for chart in charts],
    }
    print(json.dumps(to_jsonable(summary), ensure_ascii=False))
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from company.api.app import create_app

    uvicorn.run(
        create_app(question_limit=args.question_limit),
        host=args.host,
        port=args.port,
    )
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="company", description="Automated Data Analysis System")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Write a seeded demo CSV")
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--out", default="company_demo.csv")
    demo.set_defaults(func=_cmd_demo)

    run = sub.add_parser("run", help="Run the full pipeline on a CSV file")
    run.add_argument("--path", required=True)
    run.set_defaults(func=_cmd_run)

    serve = sub.add_parser("serve", help="Serve the FastAPI app")
    serve.add_argument("--port", type=int, default=8020)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument(
        "--question-limit",
        type=int,
        default=None,
        help="Per-conversation user question limit (default: COMPANY_QUESTION_LIMIT or 5)",
    )
    serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


# Compatibility alias: also allow ``from company.cli.main import main``.
sys.modules.setdefault(__name__ + ".main", sys.modules[__name__])
