# Product — Automated Data Analysis System

Status: **implemented** through the latest UI/UX round (pipeline, stub AI,
API/CLI incl. upload, PostgreSQL, browser dashboard, accounts, decision
dashboards with real content, question-led chart cards grouped by section,
Data Quality charts, Design light/dark theme, structured list answers,
full-width layout, scan-path layout, AI window controls, semantic color,
`company` rename); **verification of the newest round is in progress** (prior
build verified). Docker image refresh is in progress. A real AI model and real
authentication are still open.

## One line

An **AI-first** data analysis system: it takes data in, decides what to look at,
**makes the plots**, and lets people query the findings with AI. A dashboard is
the human-facing visual overview of the generated graphs — not a static report.

**Nobody hand-writes plot code**: the user gives data and asks or describes
what they want; the system produces the plots and analysis automatically.

## Sources (input)

Source-agnostic input path:

- **Generated demo data (v1 default)** — seeded, deterministic generator
  (products not connected yet), realistic enough to exercise analysis and plots.
- **Direct input** — local CSV first (ingest by path or upload via API), XLSX
  supported too; generated sample files for several domains and messy edge
  cases live in `data/samples/`.
- **`Company_Integration`** / **`Work_Data`** — possible future sources; format
  undecided (open question). Live connections not required.

## What it does

1. **Ingest & profile** — read data, infer types/columns, find missing values,
   duplicates, anomalies.
2. **Analysis (automatic, Python)** — explores the data, selects analyses and
   chart specs (bar, line, histogram, scatter, box, heatmap); no LLM.
3. **Charts** — rendered with **Plotly** (interactive); colored for data
   (single-series rotate palette colors per chart, category bars per point,
   multi-series palette, heatmap gradient). Each chart carries a plain-language
   **question** it answers (e.g. "How is revenue trending over time?") and a
   **section** heading; within a dashboard charts are grouped and ordered
   contiguously by section.
4. **Dashboard (main surface, local in the browser)** — dark neutral **Look B**
   by default, with an optional clean-light theme (Settings → Design). Semantic
   colors: purple for titles/section headings, coral for KPI/value titles and
   insight group headings, yellow for interaction and the asked question,
   orange for attention and AI-answer bullet markers/labels, `#BE0000`/`#FF0000`
   reserved for warning/error limit states, neutral for surfaces/data/captions
   and chart card titles. Sidebar lists **decision-making
   dashboards** grouped under **CEO**, **Leaders**, **Analyst/Scientist**.
   **Visual navigation first, then the user clicks on buttons**: the current
   view (headline, KPIs, charts, grouped insights) must let a person orient and
   understand the situation at a glance without clicking; buttons/navigation
   (sidebar dashboards, account menu, settings, AI input) are for drilling
   down or acting afterwards, not required to discover what the data says.
   **Semantic color** serves that: color signals at a glance what things do or
   mean (purple = all heading-level titles, coral = value-container titles and
   insight group headings, yellow = interactive UI and the asked question,
   orange = attention and answer list markers, reserved reds = warning/error,
   neutral = surfaces/data/captions/chart titles).
   CEO (Executive Overview, Revenue & Growth), Leaders (Region & Category
   Performance, Trends and Anomalies), Analyst/Scientist (Distributions,
   Correlations, Categories, Outliers, Data Quality). They are a first-pass
   grouping of the generated charts/key values, not deep custom analyses yet.
   Each dashboard is a scan path: title/description, headline sentence, status
   chips, 3–4 primary KPI cards, chart cards led by their question (technical
   title as a small caption, takeaway as the answer line) grouped under section
   headings, insights grouped by category. Data Quality shows KPI cards and 3
   question-led quality charts (missing values by column, distinct values by
   column, rows affected by cleaning rule) above a collapsed-by-default
   "Show cleaning log and column profile" block (diagnostics, cleaning log,
   column profile). Main content fills the width beside the sidebar (~32px
   side padding). A full read-only Settings page (sidebar: Account, AI &
   questions, Design, Data & workspace, About) opens from the account menu;
   Design switches Dark (default) / Light, saved in localStorage.
   Named **accounts** (`user1` = CEO, `user2`/`user3` = Leaders, `user4`/`user5`
   = Data Analysts by default; configurable) keep datasets separate; each
   account sees its level and below (CEO all 9, Leader 7, Data Analyst 5) —
   navigation/default-view only, not data isolation; placeholder logins, no
   passwords yet.
5. **AI window** — open by default in the dashboard, pre-filled with the
   **default question** `"What is currently relevant in this dataset?"`
   (auto-runs once on load). Answers are concise and scannable: single-fact
   answers are one sentence; multi-fact answers are a lead sentence plus
   `- Label: value` bullet lines, rendered with orange markers/labels and
   neutral values, with human-readable sources (one subdued line) and an
   honest fallback when the data can't answer; each message shows the asked
   question first. After a custom send the input resets to the pre-filled
   default question and Send stays disabled until the text changes; the
   unchanged default does nothing and in-flight requests show "Sending…" with
   no duplicate turns. The conversation is a
   scrollable bounded message list with the input row attached; a chevron
   collapses the conversation only, and a separate hide control hides the
   whole window (a bottom-right button restores it without losing the answer).
   - **Question limit per conversation** (default 5, configurable via
     `COMPANY_QUESTION_LIMIT`/CLI flag): applies to **user questions**, enforced
     server-side; the default question is **free** (not counted). Over the
     limit the API returns `429` and the UI disables input.
   - AI is a **local model or cheap cloud model** (knowledge AI only); neither
     integrated yet — ships with a **deterministic stub** that answers from the
     real data. Maybe-later graph tweaks: not planned.

## Cleaning (hybrid, no language model)

- **Normal system first — Python, maintained by us:** plain Python rules
  (trim, parse types, duplicates, invalid values, missing handling), everything
  logged.
- **Fallback (still not an LLM):** cases rules can't handle go to the system's
  own logic / pipeline extension, never to the language model.
- **The model is only the knowledge AI** for the AI window; it does not clean,
  select charts or write plots.

## Honesty requirements

- AI answers and plots must be computed from the actual data, never invented.
- When the data can't answer something, say so (explicit ungrounded fallback).

## Not in scope

- **Reports** — no HTML/PDF report document.
- Live connectors/shared databases to `Work_Data` or `Company_Integration`.
- Scheduled/streaming runs; real multi-user auth (passwords/permissions open).

## Open questions

- First real/demo dataset to validate against?
- Real authentication/passwords and role-based permissions for accounts
  (placeholder accounts exist; roles only filter dashboard visibility).
- Local vs cloud model later; when/how sibling products feed real data;
  whether analysts get an editable dashboard spec later.
