# Data Analysis System

**AI-first automated data analysis:** it ingests data, profiles, cleans and analyzes it, automatically selects and renders charts, and serves a local dashboard with role-grouped decision dashboards and an AI question bar.

## What it does

- **Ingest** — seeded demo generator; direct CSV/XLSX ingest by path or multipart upload (CSV/TSV/XLSX/XLSM, max 20 MB, UTF-16/BOM and non-UTF CSV handled).
- **Profile & clean** — types, missing values, distinct counts, ranges, duplicates and anomalies; deterministic, logged cleaning rules (no LLM in this path).
- **Analyze & chart** — automatic analysis (trends, distributions, correlations, groups, outliers) selects 16 analysis charts plus 3 data-quality charts (19 total on the current demo); Plotly figures colored for data.
- **Decision dashboards** — 9 dashboards grouped under CEO / Leaders / Analyst-Scientist, filtered by the active account's role. Each is a scan path: headline, status chips, KPI cards, insights and **question-led chart cards grouped under section headings** (e.g. Trend over time, Top contributors, Outliers).
- **Data Quality** — KPI cards, 3 question-led quality charts (missing values by column, distinct values by column, rows affected by cleaning rule) and a collapsed-by-default block with **searchable/filterable cleaning-log and column-profile tables**.
- **Accounts** — 5 default placeholder accounts: `user1` CEO, `user2`/`user3` Leaders, `user4`/`user5` Data Analysts (roles filter dashboard visibility, not data isolation; no passwords yet).
- **AI question bar** — pre-filled default question `"What is currently relevant in this dataset?"` is free; user questions are limited to 5 per conversation (`429` at the limit) and enforced server-side. Answers come from a **deterministic stub** (no real model yet), presented as briefing-style prose or a lead line plus bullet points, with human-readable sources and an honest fallback when the data cannot answer.
- **Themes** — dark warm theme by default; a clean-light theme is available in **Settings → Design** (saved per browser in `localStorage`).

## Quick start

**Docker** (app on port 8020, PostgreSQL on 5434):

```bash
docker compose up --build -d
# open http://127.0.0.1:8020
```

**Local development:**

```bash
uv sync
cd dashboard && npm ci && npm run build && cd ..
uv run company serve --port 8020          # uses PostgreSQL (DATABASE_URL)
COMPANY_STORE=memory uv run company serve --port 8020   # in-memory, no Postgres
```

Open http://127.0.0.1:8020; a demo dataset is created on first load if the account has none.

## Commands

| Command | Purpose |
|---|---|
| `uv run pytest -q` | Run the test suite (Postgres tests skip without a DB) |
| `uv run ruff check src tests` | Lint |
| `uv run company serve --port 8020 [--host 127.0.0.1] [--question-limit N]` | Serve API + built dashboard |
| `uv run company demo --out /tmp/opencode/company_demo.csv [--seed 42]` | Write a seeded demo CSV |
| `uv run company run --path <csv>` | Run the pipeline on a CSV |
| `cd dashboard && npm ci && npm run build` | Build `dashboard/dist/` |
| `.opencode/checks.json` → `dashboard` | Dashboard visual check (`.opencode/scripts/dashboard_check.sh`) |

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql://company:company@localhost:5434/company` | PostgreSQL connection |
| `COMPANY_STORE` | unset (Postgres) | `memory` uses `InMemoryStore` |
| `COMPANY_DASHBOARD_DIR` | `<repo>/dashboard/dist` | Built dashboard files |
| `COMPANY_QUESTION_LIMIT` | `5` | Per-conversation user question limit (positive int, fails startup if invalid; explicit `--question-limit` flag wins) |
| `COMPANY_ACCOUNTS` | `user1:ceo,user2:leader,user3:leader,user4:data_analyst,user5:data_analyst` | Account/role map |

## Project layout

```
src/company/      Python package: cli.py, api/, ai/, analyze/, charts/, clean/,
                  db/, ingest/, profile/, sample_data/
dashboard/        TypeScript dashboard (src/main.ts, styles.css, index.html;
                  builds to dashboard/dist/ via scripts/build.mjs)
data/samples/     7 generated CSV/XLSX sample datasets (+ README)
scripts/          generate_samples.py
tests/            pytest suite
docs/             product.md, design.md, plan.md
.opencode/        project checks manifest and dashboard check script
```

## Docs

- [`docs/product.md`](docs/product.md) — what the system does, sources, outputs, non-goals.
- [`docs/design.md`](docs/design.md) — architecture, stack, API, persistence, accounts, dashboards, UI.
- [`docs/plan.md`](docs/plan.md) — queued work and deferred items.
- [`AGENTS.md`](AGENTS.md) — working rules, commands, env summary.
- [`data/samples/README.md`](data/samples/README.md) — sample datasets.

## Not yet

Real AI model (deterministic stub stays), real authentication/passwords and permissions, editable dashboard spec for analysts, dataset management UI (rename/delete/upload button), scheduling/exports. See `docs/plan.md`.
