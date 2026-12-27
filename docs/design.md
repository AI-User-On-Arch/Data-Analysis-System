# Design — Automated Data Analysis System

Status: **all work through the newest UI/UX round implemented**; the newest
round's verification is **in progress**. Prior build verified:
`COMPANY_STORE=memory uv run pytest -q` → 109 passed, 15 skipped (Postgres
tests skip without DB); isolated Postgres test DB → 124 passed, 0 failed;
`ruff check src tests scripts` clean; dashboard visual check PASS. Newest
round: question-led chart cards grouped by section, Data Quality charts,
Design light/dark theme, structured list answers, repeated-send fix,
full-width layout, color-role refinements. Docker image refresh in progress.
A real AI model and real authentication are still open. Generated sample
datasets live in `data/samples/` (`scripts/generate_samples.py`, 7 files:
CSVs + XLSX).

## Shape

Automated analysis (own Python logic) + a bounded knowledge AI + a human
dashboard:

- **Python pipeline** cleans, profiles, analyzes, selects chart specs and
  renders figures — no LLM in this path.
- **Knowledge AI (LLM, stub now)** answers only natural-language data questions
  from the dashboard AI window; numbers come from data tools.
- **Browser dashboard (local)** shows decision dashboards and the AI window.
  It is a viewer + query UI, not a report.

## Stack (decided)

- **Python** (3.12+, `uv`; dev env runs 3.14): data layer, analysis, chart
  computation, AI layer.
  - `pandas` (+ `numpy`), `openpyxl` for Excel; **Plotly** for charts.
  - API: FastAPI. Checks: `pytest`, `ruff`.
- **TypeScript** dashboard package `company-dashboard` in `dashboard/` (`tsc`, no
  framework): builds to
  `dashboard/dist/` (`index.html`, `styles.css`, `main.js`,
  `vendor/plotly.min.js` — offline `plotly.js-dist-min`, no CDN) via
  `npm ci && npm run build`. FastAPI serves it at `/` after the `/api/*` routes
  — one service on port 8020.
- **PostgreSQL** via `psycopg` v3 + plain SQL. Migrations
  `src/company/db/001_init.sql` + `002_accounts.sql` applied idempotently at app
  startup. `COMPANY_STORE=memory` swaps `InMemoryStore` for dev/tests.
- **Docker** (`docker-compose.yml` + multi-stage `Dockerfile`): `db`
  (`postgres:16-alpine`, db/user/password `company`, `5434:5432`, volume
  `company_pgdata`, `pg_isready` healthcheck) and `app` (`node:20-alpine` builds
  `dashboard/`, `python:3.12-slim` runs `company serve --host 0.0.0.0 --port
  8020`, `8020:8020`, `DATABASE_URL=postgresql://company:company@db:5432/company`,
  `depends_on: db healthy`). Plus `.dockerignore`. Ports: app `8020`,
  PostgreSQL `5434` local dev (behind Docker mappings).
- **Config (env)**: `DATABASE_URL` (default
  `postgresql://company:company@localhost:5434/company`), `COMPANY_STORE=memory`,
  `COMPANY_DASHBOARD_DIR` (default `<repo>/dashboard/dist`),
  `COMPANY_QUESTION_LIMIT` (default 5, positive int; explicit
  `--question-limit` CLI flag wins; invalid values fail at startup),
  `COMPANY_ACCOUNTS` (default
  `user1:ceo,user2:leader,user3:leader,user4:data_analyst,user5:data_analyst`).
- **AI**: provider interface; deterministic stub now, local or cheap cloud model
  later. The stub covers overview/default question, missing/duplicates/quality,
  top-N, best/worst, compare, trend, outliers/correlation, and filters with
  honest ungrounded fallback; single-fact answers are one sentence, multi-fact
  answers a lead sentence plus `- Label: value` bullet lines. **Data**: seeded
  demo generator plus generated sample files in `data/samples/` (CSV/XLSX,
  incl. messy edge cases). Ingest decodes CSV/TSV as UTF-8/UTF-16 (with BOM)
  then latin-1.

## Module layout (`src/company/`, package `company`)

```
cli.py            uv run company {serve,demo,run}
sample_data/      seeded demo generator (products not connected yet)
ingest/           read CSV/XLSX, infer schema/types
profile/          missing %, distinct, ranges, duplicates, anomalies
clean/            deterministic logged rules → clean frame
analyze/          stats, distributions, correlations, groups, trends, outliers,
                  chart selection (own logic, no LLM)
charts/           chart spec → Plotly figure (bar, line, histogram, scatter,
                  box, heatmap)
ai/               provider interface, stub provider, service (default question,
                  per-conversation limit)
api/              FastAPI app, accounts, dashboards, narrative/takeaways,
                  storage (Postgres store; InMemoryStore when COMPANY_STORE=memory)
db/               001_init.sql, 002_accounts.sql, migrate.py
```

`dashboard/` (TypeScript) lives outside the package. AI provider stays behind
an interface so a real model plugs into `ai/` without changing UI or data layer.

## API (FastAPI)

| Method & path | Purpose |
|---|---|
| `GET /api/health` | `{"status":"ok","version":...}` |
| `GET /api/accounts` | `{"accounts":[{"id","role","role_label"},...]}` |
| `POST /api/datasets/demo` | generate + ingest a seeded demo dataset (`seed`, `name` optional; 201) |
| `POST /api/datasets/ingest` | ingest a local `.csv`/`.xlsx` by `path` (JSON body; 201) |
| `POST /api/datasets/upload` | multipart upload (`file`, optional `name`); CSV/TSV/XLSX/XLSM, max 20 MB, UTF-16/BOM and non-UTF CSV handled, empty/bad file → 400, too large → 413; 201 |
| `GET /api/datasets` | list the active account's datasets |
| `GET /api/datasets/{id}` | dashboard payload (below) |
| `POST /api/datasets/{id}/questions` | body `conversation_id` (optional), `question` → answer, sources, grounded, question_count, question_limit, remaining, is_default; `429` with limit/count when reached |
| `GET /` (+ static files) | built dashboard from `dashboard/dist`; `404` JSON if not built |

All data routes take header `X-COMPANY-ACCOUNT` (missing → first account `user1`;
unknown → `400 {"detail":"unknown account"}`). Datasets, conversations and
questions carry `account_id`; lists filter by account; cross-account
dataset/conversation access → `404`. Question limit stays per conversation.

`GET /api/datasets/{id}` payload: `id`, `name`, `created_at` (UTC-normalized
on reload), `summary` (row/column/duplicate/rows-removed/chart counts),
`key_values` (each with `tier` `primary`/`diagnostic` and optional `caption`),
`charts` (Plotly figure JSON, `takeaway` caption, plain-language `question`
ending in `?`, and group heading `section` such as Trend over time, Top
contributors, `<Measure> mix`, Outliers, Relationships, Categories,
Completeness, Schema, Cleaning), `dashboards`, `insights` (texts),
`insight_items` (`text`, `category` in trend/outlier/correlation/concentration/
quality/summary, `severity` `ok`/`info`/`attention`), `profile`,
`cleaning_log`, `ai` (`default_question`, `question_limit`). The pipeline adds
up to 3 data-quality charts (missing values by column, distinct values by
column, rows affected by cleaning rule; sections Completeness, Schema,
Cleaning) — 19 charts for the current demo (16 analysis + 3 quality); old
stored records derive `question`/`section` with fallbacks.

`dashboards` items: `{id, section, title, description, chart_ids, headline,
status_chips, kpi_labels}`; every chart is referenced in exactly one dashboard
(`max_charts` respected when unreferenced charts are placed; Data Quality shows
its 3 quality charts). Charts are ordered contiguous by section within a
dashboard. Current demo per-dashboard counts: 3 / 3 / 3 / 4 / 4 / 2 / 4 / 3 /
3 (last = Data Quality). Filtered by active account role ("see your level and
below"): CEO sees 9, Leader 7 (Leaders + Analyst/Scientist), Data Analyst 5
(Analyst/Scientist incl. Data Quality); order preserved;
`charts`/`key_values`/`insights` unchanged.

## Persistence (PostgreSQL)

Tables: `datasets` (id, account_id, name, created_at, source, raw_rows,
clean_rows, columns, profile, cleaning_log, analysis, chart_specs, charts —
jsonb payloads); `conversations` (id, account_id, dataset_id, question_limit,
question_count, created_at); `questions` (id bigserial, account_id,
conversation_id, dataset_id, question, answer, sources, grounded, is_default,
created_at). `account_id` columns come from `002_accounts.sql` with default
`'user1'`. Question limit (user questions only; default question free and not
counted) is enforced atomically: `reserve_question` locks the conversation row
(`SELECT ... FOR UPDATE`) and increments before the AI provider is called,
releasing on provider error.

## Accounts

Five default accounts with job-title roles: `user1` = CEO, `user2`/`user3` =
Leaders, `user4`/`user5` = Data Analysts (`ceo`, `leader`, `data_analyst`; only
these roles valid; `role_label` CEO / Leader / Data Analyst). Override via env
`COMPANY_ACCOUNTS` (`id:role,id:role,...`; invalid values fail at startup). **No
passwords** — placeholder logins only. Browser keys: `localStorage`
`company.account` (default `user1`), `company.theme` (`dark` default / `light`),
`sessionStorage` `company.conv.*`, `company.aiBarCollapsed.*`,
`company.aiWindowHidden.*`. Roles filter dashboard visibility only (not
data isolation; maintainers can edit all dashboards).

## Decision dashboards (first-pass grouping)

- **CEO**: Executive Overview (`ceo-executive-overview`), Revenue & Growth
  (`ceo-revenue-growth`)
- **Leaders**: Region & Category Performance (`leaders-performance`), Trends and
  Anomalies (`leaders-trends`)
- **Analyst/Scientist**: Distributions (`analyst-distributions`), Correlations
  (`analyst-correlations`), Categories (`analyst-categories`), Outliers
  (`analyst-outliers`), Data Quality (`analyst-data-quality`: KPI cards +
  3 quality charts, cleaning log and column profile collapsed by default)

They group the generated charts and key values; deep custom analyses are not
done yet.

## Dashboard

**Visual navigation first, then the user clicks on buttons.** The first job of
the dashboard is visual navigation: the current view (headline, KPIs, colored
charts, grouped insights) must let a person orient and understand the situation
at a glance without clicking. Buttons and navigation (sidebar dashboards,
account menu, settings, AI window) are for drilling down or acting after that
first visual read, not required to discover what the data says. The semantic
color roles serve this: color signals at a glance what things do or mean, so
the view is readable before any click.

**Look B (dark warm, default; Look A light from Settings → Design), semantic
color roles (dark tokens; Light uses clean-light equivalents):**

- purple `#B58CF5` — page title, sidebar section titles, main section headings
  (Charts/Insights/Key values), conversation panel title, settings headings,
  chart section group headings
- warm coral `#E8644A` — value-container titles (KPI/stat/key-value labels)
  and insight group headings (Trend/Outliers/Correlation/Concentration/Quality/
  Summary)
- yellow `#FFC233` — interaction and the asked question in the conversation
  (active nav, Send/FAB, links/focus, question block)
- orange `#FF8A3D` — attention markers/dots/chips and AI-answer bullet
  markers/labels
- `#BE0000` warning and `#FF0000` error — reserved for limit/failure states only
- warm neutrals `#F3EEE7`/`#A89F93` — surfaces, data, values, captions and
  chart card titles (question heading, takeaway answer line)

Light theme tokens: bg `#EDEDED`, surfaces `#FFFFFF`/`#F7F7F7`, borders
`#D6D3CE`, text `#1C1A17`, muted `#6E6962`; Plotly figures are restyled for the
active theme.

No decorative rotating accents on cards, KPI tiles or insight groups. Charts
are colored for data: single-series charts rotate palette colors per chart,
category bars are colored per point, multi-series use the palette and heatmaps
a gradient. KPI values are formatted human-readable (thousands separators, %).
The AI input row is labelled "Ask AI".

Left **sidebar** (~240px): brand "Data Analysis System" (no subtitle), and only
the dashboards allowed for the active role, grouped under CEO / Leaders /
Analyst/Scientist with uniform styling (section titles use the purple title
color `#B58CF5`); no dataset item or "New demo dataset" button; mobile drawer
below 900px. Top **navbar**: account button top-right (`user1 · CEO`) with
**Settings** and **Log out**; Log out → account picker with role badges, and
the chosen account loads its first dataset (or creates a demo dataset).

**Settings** is a full page (not a modal) with its own sidebar grouped in
Preferences (Account, AI & questions, Design) and Workspace (Data & workspace,
About): Account (user id, role label, Log out), AI & questions (default
question, per-conversation limit, default-free note), Design (appearance Dark
default / Light, persisted in `localStorage` `company.theme`, applied to
dashboard and charts), Data & workspace (dataset name, rows/columns/charts,
cleaning actions), About (app name/description). Read-only for now. URL keeps
`?view=settings&section=<id>` (plus dataset/dashboard); **Back to dashboards**
returns to the previous dashboard; AI window is hidden on settings.

Main content is full-width beside the sidebar (~32px side padding, no narrow
cap; settings too).

**Scan-path main view** order: dashboard title + description → `headline`
sentence → `status_chips` → 3–4 primary KPI cards (`kpi_labels` with
primary/diagnostic tier and captions) → chart cards grouped under purple
section headings → insights grouped by category with severity. Chart cards are
led by the chart's plain-language `question` (neutral heading), with the
`takeaway` as the answer line and the technical title as a small caption,
above the colored Plotly figure; charts stay contiguous by `section`. Data
Quality shows KPI cards and 3 question-led quality charts (missing values by
column, distinct values by column, rows affected by cleaning rule) above a
collapsed-by-default "Show cleaning log and column profile" details block; it
expands by default only when the dataset has no charts. URL state:
`?dataset=<id>&dashboard=<dashboard-id>`; disallowed dashboard falls back to
the first allowed.

**AI window**: combined fixed window open by default (conversation above the
attached input row). Answers are concise and scannable: single-fact answers
are one sentence; multi-fact answers (overview, top-N, compare, trend,
correlation, outliers, quality, filtered) are a lead sentence plus
`- Label: value` bullets, rendered as a spaced list with orange markers/labels
and neutral values; formatted numbers, honest ungrounded fallback, human-readable
source labels (no code keys). Messages show the asked question first, no
"Default question"/"Grounded" badges, sources as one small subdued line.
After a custom send the input resets to the pre-filled default question and
Send stays disabled until the text changes; sending the unchanged default does
nothing; in-flight requests show "Sending…" and disable Send; no duplicate
turns. Conversation is a scrollable bounded message list (every Q/A pair,
auto-scrolls to newest). Conversation id in `sessionStorage`; shows "X of Y
questions used · Z remaining"; disables input at limit (429). A chevron
collapses the conversation only (input row remains usable, no FAB); a separate
clean-view hide control hides the whole window — only then a bottom-right round
FAB appears and restores the full window without losing conversation/answer.

## Key decisions

- **Visual navigation first:** the current view must inform at a glance
  (headline, KPIs, colored charts, grouped insights); buttons/navigation are
  for drilling down or acting afterwards. Details in the Dashboard section.
- **Semantic color:** colors consistently communicate function/state (purple =
  title-level/section headings; coral = value-container/insight-group titles;
  yellow = interactive UI + asked question; orange = attention + AI-answer bullet
  markers/labels; `#BE0000`/`#FF0000` reserved for warning/error; neutral =
  surfaces/data/captions/chart titles). Details in the Dashboard section.
- **Question-led charts:** every chart carries a plain-language `question` and a
  `section`; the dashboard renders cards question-first, grouped by section.
- **Two sanctioned themes:** dark Look B is the default; Look A light is opt-in
  in Settings → Design (`company.theme`).
- **Hybrid cleaning, no LLM:** deterministic logged Python rules in `clean/`;
  unhandled cases fall to system fallback logic / pipeline extension, never to
  the language model.
- **LLM boundary:** the model is only the knowledge AI for data questions
  (maybe-later graph tweaks — not planned). It never cleans, selects charts or
  writes plots.
- No hand-written plot code per chart: `analyze/` returns chart specs and
  `charts/` renders them. Numbers in AI answers come from tool/data execution.
- Default question `"What is currently relevant in this dataset?"` is free;
  user-question limit default 5 (`COMPANY_QUESTION_LIMIT` / CLI flag; flag wins),
  enforced server-side atomically before the AI provider is called.
- Named accounts (`ceo`/`leader`/`data_analyst`) partition data per account;
  role visibility is navigation/default-view only; no passwords yet.
- Decision dashboards group generated charts/key values per role section (first
  pass; maintainers can edit all dashboards).

## Open questions

- Local vs cloud model later (no decision needed for stub v1).
- When/how the sibling products feed real data (CSV or other structure).
- Real authentication/passwords and role-based permissions.
- Whether analysts get an editable dashboard spec later.
