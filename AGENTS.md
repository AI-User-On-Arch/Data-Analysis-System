# AGENTS.md — Data Analysis System

Ground rules for working in this repo. Keep this file short (≤ ~100 lines).

## Status

- **Implemented and verified on prior build**: pipeline, stub AI with broader
  intents, FastAPI API incl. `POST /api/datasets/upload`, CLI, PostgreSQL,
  TypeScript dashboard, accounts, decision dashboards with real content,
  scan-path layout, semantic color, briefing answers, AI window controls,
  `company` rename. Prior verification: `COMPANY_STORE=memory uv run pytest -q`
  → 109 passed, 15 skipped (Postgres tests skip without DB); isolated Postgres
  test DB → 124 passed, 0 failed; `ruff check src tests scripts` clean;
  dashboard visual check PASS. Docker image refresh in progress.
- **Implemented, verification in progress (newest round)**: question-led chart
  cards grouped by section (19 demo charts: 16 analysis + 3 Data Quality),
  Data Quality quality charts with collapsed cleaning/profile details,
  Settings → Design light/dark theme (`company.theme`, dark default), AI
  answers as lead + bullet lists, repeated-send fix, full-width content, color
  roles refined (purple headings, neutral chart titles, orange answer markers,
  yellow interaction, coral values/insight groups).
- `data/samples/` has generated CSV/XLSX sample datasets
  (`scripts/generate_samples.py`, see its README).
- Docs describe decided behaviour; update them before changing code that
  contradicts them.

## Docs

- `docs/product.md` — what the system does: sources, analysis, outputs, non-goals.
- `docs/design.md` — architecture, stack, module layout, API, storage, accounts,
  dashboards, dashboard UI.
- `docs/plan.md` — queued next work and deferred items.

## Stack

- Python (3.12+, `uv`), package `company` in `src/company/` (import `company`),
  for data/analysis/AI/API; TypeScript dashboard package `company-dashboard` in
  `dashboard/` (`tsc`, no framework); PostgreSQL (`psycopg` v3 + plain SQL);
  Docker compose (`db` + `app`).

## Commands

- `uv sync`
- `uv run pytest -q` (without a Postgres DB, Postgres tests skip; set
  `DATABASE_URL` to a test DB such as `company_test` to run all)
- `uv run ruff check src tests`
- `uv run company serve --port 8020 [--host 127.0.0.1] [--question-limit N]`
- `uv run company demo --out /tmp/opencode/company_demo.csv [--seed 42]`
- `uv run company run --path <csv>` (also `uv run python -m company ...`)
- `cd dashboard && npm ci && npm run build` (builds `dashboard/dist/`)
- `docker compose up --build -d` / `docker compose down`
- Dashboard visual check: `.opencode/checks.json` entry `dashboard`
  (`harness_visual_check dashboard`)

Env: `DATABASE_URL` (default
`postgresql://company:company@localhost:5434/company`), `COMPANY_STORE=memory`
(InMemoryStore), `COMPANY_DASHBOARD_DIR`, `COMPANY_QUESTION_LIMIT` (positive
int, default 5; explicit CLI flag wins; invalid fails startup),
`COMPANY_ACCOUNTS`
(default `user1:ceo,user2:leader,user3:leader,user4:data_analyst,user5:data_analyst`).

## Rules

- Docs first: change `product.md` / `design.md` before changing behaviour.
- Smallest change that solves the task; follow existing structure and naming.
- Write only what is decided or clearly marked as a proposal/open question.
- AI coding agents are used to build and maintain this product (dev-time).
  That is separate from the runtime knowledge AI inside the product.
- Numbers and results come from real runs; never fabricate them.
- Verify with real commands and real outputs; report what was actually checked.
