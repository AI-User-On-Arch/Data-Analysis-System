<!-- evals: review_after=14 low_limit=4 cleanup_every=50 cleanup_count=0 evals_since_cleanup=38 new_since_review=3 -->
# Project evals

<!-- active:start -->

## E-0004 · 2026-12-27 16:08 · normal · system · implementation
System: backend-api-ai
Functionality: high
Security: medium
Caveat: POST /api/datasets/ingest accepts any local path (local-only app; restrict later); question counters in-memory so not durable/Postgres yet.

## E-0007 · 2026-12-27 16:10 · normal · system · check
System: v1-core-checks
Functionality: high
Security: medium
Caveat: Only automated tests/lint/CLI smoke were run; no live uvicorn server/curl run and no dashboard exists yet; ingest endpoint unrestricted path.

## E-0022 · 2026-12-27 16:39 · normal · system · check
System: dashboard-accounts-dashboards
Functionality: high
Security: medium
Caveat: No passwords/login (placeholder accounts); role filtering is navigation-level, not per-dashboard data isolation (agreed A); path-based ingest remains local-only.

<!-- active:end -->

## Resolved

<!-- archived:start -->

### E-0001 · high · 2026-12-27 16:03
Original: 2026-12-27 16:03 · normal · system · implementation
Entry E-0001 · 2026-12-27 16:03 · normal · system · implementation
System: docs
Functionality: high
Security: high

### E-0002 · high · 2026-12-27 16:08
Original: 2026-12-27 16:08 · normal · system · implementation
Entry E-0002 · 2026-12-27 16:08 · normal · system · implementation
System: dasys scaffold/ai/api/cli
Functionality: high
Security: high
Caveat: AI stub is intentionally canned/data-backed for UI testing only; question counters are in-memory, not Postgres yet.

### E-0003 · high · 2026-12-27 16:08
Original: 2026-12-27 16:08 · normal · system · check
Entry E-0003 · 2026-12-27 16:08 · normal · system · check
System: dasys scaffold/ai/api/cli
Functionality: high
Security: high

### E-0005 · high · 2026-12-27 16:09
Original: 2026-12-27 16:09 · normal · system · implementation
Entry E-0005 · 2026-12-27 16:09 · normal · system · implementation
System: data pipeline (sample_data, ingest, profile, clean, analyze, charts)
Functionality: high
Security: high
Caveat: Analyzer chart selection/priority and insight phrasing are heuristics; dates auto-resample to months when >60 distinct dates; cleaned datetime NaT is filled with the most frequent date (extension beyond the numeric-median/Unknown rule).

### E-0006 · high · 2026-12-27 16:09
Original: 2026-12-27 16:09 · normal · system · check
Entry E-0006 · 2026-12-27 16:09 · normal · system · check
System: data pipeline (sample_data, ingest, profile, clean, analyze, charts)
Functionality: high
Security: high

### E-0008 · high · 2026-12-27 16:16
Original: 2026-12-27 16:16 · normal · system · implementation
Entry E-0008 · 2026-12-27 16:16 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Visual check covered desktop 1440px; collapsible quality tables and 429 UI state were verified in code/API but not clicked in a browser.

### E-0009 · high · 2026-12-27 16:16
Original: 2026-12-27 16:16 · normal · system · check
Entry E-0009 · 2026-12-27 16:16 · normal · system · check
System: dashboard frontend
Functionality: high
Security: high
Caveat: Headless Chromium screenshot tested served dashboard at 1440x1200 and 1440x4000; no interactive clicks.

### E-0010 · high · 2026-12-27 16:20
Original: 2026-12-27 16:20 · normal · system · implementation
Entry E-0010 · 2026-12-27 16:20 · normal · system · implementation
System: PostgreSQL persistence (storage protocol + db store)
Functionality: high
Security: high
Caveat: Conversations for a dataset_id are only validated when the conversation is first created (both stores); existing conversations keep working even if the passed dataset_id differs.

### E-0011 · high · 2026-12-27 16:20
Original: 2026-12-27 16:20 · normal · system · check
Entry E-0011 · 2026-12-27 16:20 · normal · system · check
System: PostgreSQL persistence (storage protocol + db store)
Functionality: high
Security: high

### E-0012 · high · 2026-12-27 16:25
Original: 2026-12-27 16:25 · normal · system · implementation
Entry E-0012 · 2026-12-27 16:25 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Dark chart theming is done client-side over backend figures (title suppressed because chart cards show titles); mobile drawer and collapse tested headlessly via CDP at desktop and 800px widths.

### E-0013 · high · 2026-12-27 16:26
Original: 2026-12-27 16:26 · normal · system · implementation
Entry E-0013 · 2026-12-27 16:26 · normal · system · implementation
System: API config + Docker dashboard integration
Functionality: high
Security: high

### E-0014 · high · 2026-12-27 16:26
Original: 2026-12-27 16:26 · normal · system · check
Entry E-0014 · 2026-12-27 16:26 · normal · system · check
System: API config + Docker dashboard integration
Functionality: high
Security: high

### E-0015 · high · 2026-12-27 16:30
Original: 2026-12-27 16:30 · normal · system · implementation
Entry E-0015 · 2026-12-27 16:30 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Verified account switching, header propagation, 404 fallback, settings and picker via CDP at 1440x1200; not re-tested under PostgreSQL store or overridden DASYS_ACCOUNTS.

### E-0016 · high · 2026-12-27 16:32
Original: 2026-12-27 16:32 · normal · system · implementation
Entry E-0016 · 2026-12-27 16:32 · normal · system · implementation
System: Accounts + decision dashboards (API, Postgres migration, payload)
Functionality: high
Security: high
Caveat: Dashboard grouping is title/kind heuristics over existing charts; dashboards other than data-quality may be empty for unusual datasets (e.g. numeric-only has no category/outlier charts).

### E-0017 · high · 2026-12-27 16:32
Original: 2026-12-27 16:32 · normal · system · check
Entry E-0017 · 2026-12-27 16:32 · normal · system · check
System: Accounts + decision dashboards (API, Postgres migration, payload)
Functionality: high
Security: high

### E-0018 · high · 2026-12-27 16:33
Original: 2026-12-27 16:33 · normal · system · implementation
Entry E-0018 · 2026-12-27 16:33 · normal · system · implementation
System: Accounts roles/labels (ceo/leader/data_analyst)
Functionality: high
Security: high

### E-0019 · high · 2026-12-27 16:33
Original: 2026-12-27 16:33 · normal · system · check
Entry E-0019 · 2026-12-27 16:33 · normal · system · check
System: Accounts roles/labels (ceo/leader/data_analyst)
Functionality: high
Security: high

### E-0020 · high · 2026-12-27 16:36
Original: 2026-12-27 16:36 · normal · system · implementation
Entry E-0020 · 2026-12-27 16:36 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Dashboards verified via CDP at 1440x1200 and 800px mobile; missing-dashboards fallback is defensive in code but the live backend already supplies dashboards.

### E-0021 · high · 2026-12-27 16:37
Original: 2026-12-27 16:37 · normal · system · implementation
Entry E-0021 · 2026-12-27 16:37 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Verified role-filtered dashboards via CDP for user1 (CEO), user4 (Data Analyst) and user2 (Leader) against live in-memory backend; accounts override env not tested.

### E-0023 · high · 2026-12-27 16:44
Original: 2026-12-27 16:44 · normal · system · implementation
Entry E-0023 · 2026-12-27 16:44 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Palette changes verified via CDP at 1440x1200 including actual 429 limit state; #FF0000 appears only on error/limit states, coral #E8644A used for ordinary warm red.

### E-0024 · high · 2026-12-27 16:44
Original: 2026-12-27 16:44 · normal · system · check
Entry E-0024 · 2026-12-27 16:44 · normal · system · check
System: docker-integration
Functionality: high
Security: high
Caveat: Docker smoke verified API/static/accounts/role-filter/limit behaviour and new-palette asset hashes; visual look itself was not reviewed here.

### E-0025 · high · 2026-12-27 16:48
Original: 2026-12-27 16:48 · normal · system · implementation
Entry E-0025 · 2026-12-27 16:48 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: CSS-only sidebar uniform group styling verified in fresh 1440x1200 headless screenshot.

### E-0026 · high · 2026-12-27 16:53
Original: 2026-12-27 16:53 · normal · system · implementation
Entry E-0026 · 2026-12-27 16:53 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Settings full page verified live on port 8020 with CDP 1440x1200, including reload and Back; no runtime errors.

### E-0027 · high · 2026-12-27 16:59
Original: 2026-12-27 16:59 · normal · system · implementation
Entry E-0027 · 2026-12-27 16:59 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Combined fixed AI window verified live on dev port 8031 with CDP at 1440x1200; user's 8020 stack untouched.

### E-0028 · high · 2026-12-27 17:07
Original: 2026-12-27 17:07 · normal · system · implementation
Entry E-0028 · 2026-12-27 17:07 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Verified live on spare port 8031 with real landed payload fields and again with API fields stripped via CDP interception to confirm fallbacks; user's 8020 stack untouched.

### E-0029 · high · 2026-12-27 17:12
Original: 2026-12-27 17:12 · normal · system · implementation
Entry E-0029 · 2026-12-27 17:12 · normal · system · implementation
System: dashboard frontend
Functionality: high
Security: high
Caveat: Implementation-only per user clarification; build exit 0, deep live CDP checks left to Testing worker.

### E-0030 · high · 2026-12-27 17:18
Original: 2026-12-27 17:18 · normal · system · implementation
Entry E-0030 · 2026-12-27 17:18 · normal · system · implementation
System: sample data generator
Functionality: high
Security: high
Caveat: Generator and all seven sample files passed CLI smoke; no test-suite run per brief.

### E-0031 · high · 2026-12-27 17:18
Original: 2026-12-27 17:18 · normal · system · check
Entry E-0031 · 2026-12-27 17:18 · normal · system · check
System: tests-and-visual-check
Functionality: high
Security: high
Test_coverage: high

### E-0032 · high · 2026-12-27 17:21
Original: 2026-12-27 17:21 · normal · system · check
Entry E-0032 · 2026-12-27 17:21 · normal · system · check
System: dashboard frontend
Functionality: high
Security: high
Caveat: Light readiness check only, not full test suite; one backend takeaway issue reported.

### E-0033 · high · 2026-12-27 17:24
Original: 2026-12-27 17:24 · normal · system · implementation
Entry E-0033 · 2026-12-27 17:24 · normal · system · implementation
System: dashboard colors
Functionality: high
Security: high
Caveat: Visual verification was one headless screenshot of the sales overview; multi-series palette/heatmap intentionally keep colors.

### E-0034 · high · 2026-12-27 17:31
Original: 2026-12-27 17:31 · normal · system · implementation
Entry E-0034 · 2026-12-27 17:31 · normal · system · implementation
System: dashboard UI
Functionality: high
Security: high
Caveat: Single-headless screenshot check on demo and sales_clean; Testing owns broader verification.

### E-0035 · high · 2026-12-27 18:04
Original: 2026-12-27 18:04 · normal · system · implementation
Entry E-0035 · 2026-12-27 18:04 · normal · system · implementation
System: docs
Functionality: high
Security: high
Caveat: Newest UI round documented as implemented with verification in progress, per brief; dashboard/styles.css header color comment still says chart titles purple and orange attention only (not edited, out of docs scope).

### E-0036 · high · 2026-12-27 18:05
Original: 2026-12-27 18:05 · normal · system · implementation
Entry E-0036 · 2026-12-27 18:05 · normal · system · implementation
System: dashboard-checks
Functionality: high
Security: high

### E-0037 · high · 2026-12-27 18:05
Original: 2026-12-27 18:05 · normal · system · check
Entry E-0037 · 2026-12-27 18:05 · normal · system · check
System: dashboard-checks
Functionality: high
Security: high

### E-0038 · high · 2026-12-27 18:08
Original: 2026-12-27 18:08 · normal · system · implementation
Entry E-0038 · 2026-12-27 18:08 · normal · system · implementation
System: dashboard
Functionality: high
Security: high

<!-- archived:end -->
