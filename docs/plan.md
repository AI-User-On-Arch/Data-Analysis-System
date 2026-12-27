# Plan — next work queue

Current state: all work through the newest UI/UX round is implemented; the
newest round's verification is **in progress**. Prior build verified:
`COMPANY_STORE=memory uv run pytest -q` → 109 passed, 15 skipped (Postgres tests
skip without DB); isolated Postgres test DB → 124 passed, 0 failed;
`ruff check src tests scripts` clean; dashboard visual check PASS; `company`
rename complete. Docker image refresh in progress.

## Now / queued

1. **Generated data files — done.** `scripts/generate_samples.py` produces 7
   files under `data/samples/` (see `data/samples/README.md`):
   - `sales_clean.csv` (250×8), `support_tickets.csv` (200×7),
     `marketing_campaigns.csv` (120×8), `messy_sales.csv` (160×8),
     `all_categorical.csv` (60×5), `tiny.csv` (6×4), `sales_q1.xlsx` (90×8)
   - covers sales, support/operations, marketing and messy edge cases (missing,
     duplicates, invalid values, all-categorical, small)
   - CLI smoke on each file exited 0 (charts rendered: 8 / 8 / 12 / 8 / 2 / 6 /
     8 respectively).
2. **Dashboards render what they should — done.** Real content per dashboard
   for all 9 dashboards, **19 charts total** (16 analysis + 3 Data Quality);
   current demo per-dashboard chart counts 3 / 3 / 3 / 4 / 4 / 2 / 4 / 3 / 3
   (last = Data Quality). All 7 sample files yield 9 dashboards with no
   crashes; old stored records fall back gracefully (chart `question`/`section`
   derived with fallbacks). Each chart has a plain-language question; charts are
   ordered contiguous by section within a dashboard. Sample-content audit fixes
   made: humanized labels, distinct takeaways, consistent outlier chips,
   categorical-only headlines, period bars keep all periods.
3. **Verification — in progress (newest build).** Prior build: memory suite 109
   passed / 15 skipped; isolated Postgres test DB 124 passed / 0 failed; ruff
   clean on `src`, `tests`, `scripts`; dashboard visual check PASS. Re-run
   suite and dashboard visual check on the newest round (question/section
   charts, Data Quality quality charts, Design theme, list answers, send fix,
   full-width layout). Final Docker image rebuild/stack verification pending.
4. **Latest UI/UX round — implemented, verification in progress.** Question-led
   chart cards grouped by purple section headings; data-quality charts with
   collapsed cleaning/profile details; Settings → Design Dark (default) / Light
   theme (`company.theme`); AI answers as lead + orange-marked bullet lists;
   repeated-send fix; full-width content; refined color roles.

## Not now / deferred (decided)

- Real AI model (stub knowledge-AI stays).
- Authentication/passwords (placeholder accounts remain).
- Editable dashboard spec for analysts.
- Dataset management UI (rename/delete/upload button; API upload exists, UI
  button deferred).
- Scheduling/exports.
