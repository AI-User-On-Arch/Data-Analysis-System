#!/usr/bin/env bash
# Visual check for the built company dashboard (dark Look B, accounts, dashboards).
# Starts the app on a free local port in memory mode (log in /tmp/opencode),
# waits for /api/health, seeds the demo dataset, screenshots the dashboard with
# headless Chromium, verifies sidebar sections/dashboards, account header, AI
# conversation and active-dashboard charts in the rendered DOM, kills server.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
mkdir -p .opencode/artifacts /tmp/opencode

OUT="$ROOT/.opencode/artifacts/dashboard.png"
LOG="/tmp/opencode/company-dashboard-check.log"
PROFILE_DIR="/tmp/opencode/chrome-check"
DIST="$ROOT/dashboard/dist"
PY="$ROOT/.venv/bin/python"

if [ ! -f "$DIST/index.html" ]; then
  echo "dashboard/dist missing; building with npm run build..."
  if ! (cd dashboard && npm run build) >/tmp/opencode/dashboard-build.log 2>&1; then
    echo "dashboard build failed:"
    tail -n 15 /tmp/opencode/dashboard-build.log
    exit 3
  fi
fi
if [ ! -f "$DIST/vendor/plotly.min.js" ]; then
  echo "missing $DIST/vendor/plotly.min.js"
  exit 3
fi

PORT="$("$PY" - <<'PY'
import socket
s = socket.socket()
s.bind(("127.0.0.1", 0))
print(s.getsockname()[1])
s.close()
PY
)"
echo "port: $PORT"

COMPANY_STORE=memory COMPANY_DASHBOARD_DIR="$DIST" \
  "$PY" -m company serve --host 127.0.0.1 --port "$PORT" >"$LOG" 2>&1 &
SERVER_PID=$!
cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT

ready=0
for _ in $(seq 1 80); do
  if curl -fsS "http://127.0.0.1:$PORT/api/health" >/tmp/opencode/company-health.json 2>/dev/null; then
    ready=1
    break
  fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    echo "server exited early:"
    tail -n 20 "$LOG"
    exit 2
  fi
  sleep 0.25
done
if [ "$ready" != "1" ]; then
  echo "server not ready on 127.0.0.1:$PORT"
  tail -n 20 "$LOG"
  exit 2
fi
echo "health: $(cat /tmp/opencode/company-health.json)"

DEMO="$(curl -fsS -X POST "http://127.0.0.1:$PORT/api/datasets/demo" \
  -H 'Content-Type: application/json' -d '{"seed":42,"name":"Demo"}')"
printf '%s' "$DEMO" >/tmp/opencode/company-check-demo.json
DATASET_ID="$(printf '%s' "$DEMO" | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["id"])')"
echo "dataset: $DATASET_ID"
PAYLOAD="/tmp/opencode/company-check-payload.json"
curl -fsS "http://127.0.0.1:$PORT/api/datasets/$DATASET_ID" >"$PAYLOAD"

# Root must serve the dashboard HTML (not JSON / 404).
ROOT_STATUS="$(curl -s -o /tmp/opencode/company-root.html -w '%{http_code}' "http://127.0.0.1:$PORT/")"
if [ "$ROOT_STATUS" != "200" ]; then
  echo "GET / returned $ROOT_STATUS"
  exit 2
fi

rm -rf "$PROFILE_DIR"
rm -f "$OUT"
DOM="/tmp/opencode/company-check-dom.html"
URL="http://127.0.0.1:$PORT/?dataset=$DATASET_ID"

set +e
timeout 45 chromium --headless --disable-gpu --no-sandbox --disable-dev-shm-usage \
  --user-data-dir="$PROFILE_DIR" --window-size=1440,2300 --hide-scrollbars \
  --virtual-time-budget=10000 --screenshot="$OUT" "$URL" >/tmp/opencode/chrome-shot.log 2>&1
SHOT_RC=$?
set -e
if [ "$SHOT_RC" -ne 0 ] || [ ! -s "$OUT" ]; then
  echo "screenshot failed rc=$SHOT_RC"
  tail -n 15 /tmp/opencode/chrome-shot.log
  exit 4
fi

set +e
timeout 45 chromium --headless --disable-gpu --no-sandbox --disable-dev-shm-usage \
  --user-data-dir="$PROFILE_DIR" --window-size=1440,1200 \
  --virtual-time-budget=10000 --dump-dom "$URL" >"$DOM" 2>/tmp/opencode/chrome-dom.log
DOM_RC=$?
set -e
if [ "$DOM_RC" -ne 0 ] || [ ! -s "$DOM" ]; then
  echo "dump-dom failed rc=$DOM_RC"
  tail -n 15 /tmp/opencode/chrome-dom.log
  exit 4
fi

QUALITY_DOM="/tmp/opencode/company-check-quality-dom.html"
QUALITY_URL="$URL&dashboard=analyst-data-quality"
set +e
timeout 45 chromium --headless --disable-gpu --no-sandbox --disable-dev-shm-usage \
  --user-data-dir="$PROFILE_DIR" --window-size=1440,1200 \
  --virtual-time-budget=10000 --dump-dom "$QUALITY_URL" >"$QUALITY_DOM" 2>/tmp/opencode/chrome-quality-dom.log
QUALITY_RC=$?
set -e
if [ "$QUALITY_RC" -ne 0 ] || [ ! -s "$QUALITY_DOM" ]; then
  echo "quality dump-dom failed rc=$QUALITY_RC"
  tail -n 15 /tmp/opencode/chrome-quality-dom.log
  exit 4
fi

DESIGN_DOM="/tmp/opencode/company-check-design-dom.html"
DESIGN_URL="$URL&view=settings&section=design"
set +e
timeout 45 chromium --headless --disable-gpu --no-sandbox --disable-dev-shm-usage \
  --user-data-dir="$PROFILE_DIR" --window-size=1440,1200 \
  --virtual-time-budget=10000 --dump-dom "$DESIGN_URL" >"$DESIGN_DOM" 2>/tmp/opencode/chrome-design-dom.log
DESIGN_RC=$?
set -e
if [ "$DESIGN_RC" -ne 0 ] || [ ! -s "$DESIGN_DOM" ]; then
  echo "design dump-dom failed rc=$DESIGN_RC"
  tail -n 15 /tmp/opencode/chrome-design-dom.log
  exit 4
fi

"$PY" - "$DOM" "$OUT" "$DIST/styles.css" "$QUALITY_DOM" "$DESIGN_DOM" "$PAYLOAD" <<'PY'
import html
import json
import re
import sys
from pathlib import Path

dom_path = Path(sys.argv[1])
shot_path = Path(sys.argv[2])
css_path = Path(sys.argv[3])
quality_dom_path = Path(sys.argv[4])
design_dom_path = Path(sys.argv[5])
payload_path = Path(sys.argv[6])
dom = dom_path.read_text(encoding="utf-8", errors="replace")
shot = shot_path.stat().st_size
css = css_path.read_text(encoding="utf-8")
css_lower = css.lower()
index_html = css_path.with_name("index.html").read_text(encoding="utf-8")
main_js = css_path.with_name("main.js").read_text(encoding="utf-8")
quality_dom = quality_dom_path.read_text(encoding="utf-8", errors="replace")
design_dom = design_dom_path.read_text(encoding="utf-8", errors="replace")
payload = json.loads(payload_path.read_text(encoding="utf-8"))


def strip_tags(fragment: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    return re.sub(r"\s+", " ", text).strip()


def tag_with_id(document: str, element_id: str) -> str:
    match = re.search(rf'<[a-zA-Z][^>]*\bid="{re.escape(element_id)}"[^>]*>', document, re.S)
    return match.group(0) if match else ""


def is_hidden(document: str, element_id: str) -> bool:
    tag = tag_with_id(document, element_id)
    return bool(tag) and bool(re.search(r"\bhidden\b", tag))


sidebar_match = re.search(r'<aside[^>]*id="sidebar".*?</aside>', dom, re.S)
sidebar_html = sidebar_match.group(0) if sidebar_match else ""
sidebar_text = strip_tags(sidebar_html)

section_titles = [
    strip_tags(m) for m in re.findall(r'class="nav-section-title"[^>]*>(.*?)</p>', dom, re.S)
]
section_counts = re.findall(r'aria-label="(\d+) dashboards?"', dom)
dashboard_ids = re.findall(r'data-dashboard-id="([^"]+)"', dom)
dashboard_titles = [
    strip_tags(m)
    for m in re.findall(r'data-dashboard-id="[^"]+"[^>]*>(.*?)</button>', dom, re.S)
]

acct_id_match = re.search(r'id="account-button-id"[^>]*>(.*?)<', dom, re.S)
acct_role_match = re.search(r'id="account-button-role"[^>]*>(.*?)<', dom, re.S)
account_id = strip_tags(acct_id_match.group(1)) if acct_id_match else ""
account_role = strip_tags(acct_role_match.group(1)) if acct_role_match else ""

title_match = re.search(r'id="dashboard-title"[^>]*>(.*?)</h1>', dom, re.S)
dashboard_title = strip_tags(title_match.group(1)) if title_match else ""

plotly_charts = len(re.findall(r'class="[^"]*\bjs-plotly-plot\b', dom))
svg_charts = len(re.findall(r'<svg[^>]*class="[^"]*main-svg', dom))

answer_texts = [
    strip_tags(m)
    for m in re.findall(r'class="ai-message-text[^"]*"[^>]*>(.*?)</div>', dom, re.S)
]
answer_text = answer_texts[-1] if answer_texts else ""
answer_bullet_items = len(re.findall(r'class="ai-answer-list-item"', dom))
answer_bullet_labels = len(re.findall(r'class="ai-answer-bullet-label"', dom))
question_texts = [
    strip_tags(m)
    for m in re.findall(r'<h3[^>]*class="ai-message-question"[^>]*>(.*?)</h3>', dom, re.S)
]
ai_bar_label_match = re.search(
    r'<label[^>]*class="ai-bar-label"[^>]*>(.*?)</label>', dom, re.S
)
ai_bar_label = strip_tags(ai_bar_label_match.group(1)) if ai_bar_label_match else ""
ai_panel_title_match = re.search(r'id="ai-panel-title"[^>]*>(.*?)</h2>', dom, re.S)
ai_panel_title = strip_tags(ai_panel_title_match.group(1)) if ai_panel_title_match else ""
sources_texts = [
    strip_tags(m)
    for m in re.findall(r'<p[^>]*class="ai-sources-line"[^>]*>(.*?)</p>', dom, re.S)
]
sources_text = sources_texts[-1] if sources_texts else ""
messages = re.findall(r'<article class="ai-message[^"]*"[^>]*>.*?</article>', dom, re.S)
last_message = messages[-1] if messages else ""
question_before_answer = (
    last_message.find("ai-message-question") != -1
    and last_message.find("ai-message-answer") != -1
    and last_message.find("ai-message-question") < last_message.find("ai-message-answer")
)
conversation_badge_free = bool(messages) and not re.search(
    r"badge-default|badge-grounded|badge-ungrounded|badge-row|ai-answer-card|Not grounded",
    "".join(messages),
)
counter_match = re.search(r'id="ai-answer-counter"[^>]*>(.*?)</p>', dom, re.S)
counter_text = strip_tags(counter_match.group(1)) if counter_match else ""
error_open = bool(re.search(r'<div[^>]*id="error-banner"(?![^>]*\bhidden\b)[^>]*>', dom))

# Scan path: headline, status chips, KPI cards, chart takeaways, grouped insights.
headline_match = re.search(r'<p[^>]*id="dashboard-headline"[^>]*>(.*?)</p>', dom, re.S)
headline = strip_tags(headline_match.group(1)) if headline_match else ""
chip_spans = re.findall(
    r'<span class="status-chip status-chip--([a-z]+)"[^>]*>(.*?)</span>', dom, re.S
)
chip_severities = [severity for severity, _ in chip_spans]
chip_labels = [strip_tags(label) for _, label in chip_spans]
kpi_labels = [
    strip_tags(m) for m in re.findall(r'<p class="kpi-label"[^>]*>(.*?)</p>', dom, re.S)
]
kpi_values = [
    strip_tags(m) for m in re.findall(r'<span class="kpi-value"[^>]*>(.*?)</span>', dom, re.S)
]
chart_takeaways = [
    strip_tags(m)
    for m in re.findall(r'<p class="chart-takeaway"[^>]*>(.*?)</p>', dom, re.S)
]
insight_groups = []
for category, inner in re.findall(
    r'<section class="card insight-group-card"[^>]*data-category="([^"]+)"[^>]*>(.*?)</section>',
    dom,
    re.S,
):
    group_title = re.search(r'class="insight-group-title"[^>]*>(.*?)</h3>', inner, re.S)
    group_count = re.search(r'class="insight-group-count"[^>]*>(.*?)</span>', inner, re.S)
    insight_groups.append(
        {
            "category": category,
            "title": strip_tags(group_title.group(1)) if group_title else "",
            "count": strip_tags(group_count.group(1)) if group_count else "",
            "items": len(re.findall(r'class="insight-item insight-item--', inner)),
        }
    )
insight_item_count = len(re.findall(r'class="insight-item insight-item--', dom))
insight_severities = re.findall(r'class="insight-item insight-item--([a-z]+)"', dom)

conversation_panel_hidden = is_hidden(dom, "ai-conversation-panel")
ai_bar_hidden = is_hidden(dom, "ai-bar")
fab_hidden = is_hidden(dom, "ai-fab")
input_tag = tag_with_id(dom, "ai-input")
input_enabled = bool(input_tag) and not re.search(r"\bdisabled\b", input_tag)
quality_view_hidden = is_hidden(dom, "quality-view")

# Expected values come from the API payload (CEO default dashboard).
dashboards_by_id = {item["id"]: item for item in payload["dashboards"]}
exec_dash = dashboards_by_id["ceo-executive-overview"]
quality_dash = dashboards_by_id["analyst-data-quality"]
charts_by_id = {chart["id"]: chart for chart in payload["charts"]}
expected_headline = exec_dash["headline"]
expected_chip_labels = [chip["label"] for chip in exec_dash["status_chips"]]
expected_chip_severities = [chip["severity"] for chip in exec_dash["status_chips"]]
expected_kpi_labels = exec_dash["kpi_labels"]
exec_chart_ids = set(exec_dash["chart_ids"])
expected_takeaways = [
    chart["takeaway"] for chart in payload["charts"] if chart["id"] in exec_chart_ids
]
expected_insight_count = len(payload["insight_items"])
expected_categories = sorted({item["category"] for item in payload["insight_items"]})
dom_chart_cards = len(re.findall(r'class="card chart-card"', dom))
chart_section_titles = [
    strip_tags(m)
    for m in re.findall(
        r'<h3[^>]*class="chart-section-title"[^>]*>(.*?)</h3>', dom, re.S
    )
]
chart_section_counts = [
    strip_tags(m)
    for m in re.findall(
        r'<span[^>]*class="chart-section-count"[^>]*>(.*?)</span>', dom, re.S
    )
]
chart_questions = [
    strip_tags(m)
    for m in re.findall(
        r'<h3[^>]*class="chart-title chart-question"[^>]*>(.*?)</h3>', dom, re.S
    )
]

# Content contract: 19 demo charts (16 analysis + 3 data quality), per-dashboard
# counts, grouped box takeaway.
expected_demo_chart_count = 19
expected_dashboard_chart_counts = {
    "ceo-executive-overview": 3,
    "ceo-revenue-growth": 3,
    "leaders-performance": 3,
    "leaders-trends": 4,
    "analyst-distributions": 4,
    "analyst-correlations": 2,
    "analyst-categories": 4,
    "analyst-outliers": 3,
    "analyst-data-quality": 3,
}
payload_chart_ids = [chart["id"] for chart in payload["charts"]]
payload_chart_questions = [chart.get("question") for chart in payload["charts"]]
payload_chart_sections = [chart.get("section") for chart in payload["charts"]]
payload_dash_counts = {
    item["id"]: len(item["chart_ids"]) for item in payload["dashboards"]
}


def expected_section_groups(charts):
    titles = []
    counts = []
    for chart in charts:
        section = chart["section"]
        if not titles or titles[-1] != section:
            titles.append(section)
            counts.append(0)
        counts[-1] += 1
    return titles, [
        f"{count} chart{'' if count == 1 else 's'}" for count in counts
    ]


exec_charts = [charts_by_id[cid] for cid in exec_dash["chart_ids"]]
expected_exec_sections, expected_exec_section_counts = expected_section_groups(
    exec_charts
)
expected_exec_questions = [chart["question"] for chart in exec_charts]
quality_charts = [charts_by_id[cid] for cid in quality_dash["chart_ids"]]
expected_quality_sections, expected_quality_section_counts = expected_section_groups(
    quality_charts
)
expected_quality_questions = [chart["question"] for chart in quality_charts]

# All charts have distinct humanized questions and non-empty humanized sections;
# every dashboard keeps its sections contiguous.
descriptors_ok = (
    len(payload_chart_questions) == len(set(payload_chart_questions))
    and all(
        isinstance(q, str) and q.strip() and q.strip().endswith("?") and "_" not in q
        for q in payload_chart_questions
    )
    and all(
        isinstance(s, str) and s.strip() and "_" not in s
        for s in payload_chart_sections
    )
)
for item in payload["dashboards"]:
    seq = [charts_by_id[cid]["section"] for cid in item["chart_ids"]]
    collapsed = []
    for section_seq in seq:
        if not collapsed or collapsed[-1] != section_seq:
            collapsed.append(section_seq)
    if len(collapsed) != len(set(collapsed)):
        descriptors_ok = False
payload_missing_takeaways = [
    chart["id"]
    for chart in payload["charts"]
    if not isinstance(chart.get("takeaway"), str) or not chart["takeaway"].strip()
]
payload_refs = {cid for item in payload["dashboards"] for cid in item["chart_ids"]}
box_charts = [
    chart
    for chart in payload["charts"]
    if (chart.get("figure") or {}).get("data")
    and all(trace.get("type") == "box" for trace in chart["figure"]["data"])
]
grouped_box = next(
    (
        chart
        for chart in box_charts
        if len(chart["figure"]["data"]) >= 2
        and "region" in str(chart.get("title", "")).lower()
    ),
    None,
)
spread_box = next(
    (
        chart
        for chart in box_charts
        if len(chart["figure"]["data"]) == 1
    ),
    None,
)
grouped_vs_spread_ok = bool(
    grouped_box
    and spread_box
    and grouped_box["takeaway"] != spread_box["takeaway"]
    and any(
        token in grouped_box["takeaway"].lower()
        for token in ("highest", "lowest", "median", "widest", "range")
    )
    and "outlier" not in grouped_box["takeaway"].lower()
)
css_no_comments = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
single_color_ok = (
    'palette: ["#FFC233", "#FF8A3D", "#E8644A", "#B58CF5"]' in main_js
    and 'palette: ["#E0A800", "#E8740C", "#D64545", "#7E57C2"]' in main_js
    and "function paletteColorAt(index, offset = 0)" in main_js
    and "const singleSeries = traceCount <= 1;" in main_js
    and "paletteColorAt(0, offset)" in main_js
    and "paletteColorAt(traceIndex, offset)" in main_js
    and "const categoryBars = singleSeries &&" in main_js
    and "xValues.map((_, index) => paletteColorAt(index, offset))" in main_js
    and '[0, "#9270D0"]' in main_js
    and '[0.35, "#A89F93"]' in main_js
    and '[0.75, "#FFC233"]' in main_js
    and '[1, "#E8644A"]' in main_js
    and '[0, "#7E57C2"]' in main_js
    and '[0.35, "#A98BD8"]' in main_js
    and '[0.75, "#E0A800"]' in main_js
    and '[1, "#D64545"]' in main_js
)
kpi_format_ok = (
    "function formatNumber(value, maxFractionDigits = 2)" in main_js
    and 'toLocaleString("en-US"' in main_js
    and "function formatKpiDisplay(value, unit)" in main_js
    and 'unitText === "%"' in main_js
    and any(re.search(r"\d,\d", value) or value.endswith("%") for value in kpi_values)
)
reserved_red_ok = all(
    len(re.findall(re.escape(token), css_no_comments, re.IGNORECASE)) >= 2
    and token not in main_js.lower()
    and token not in index_html.lower()
    and token
    not in re.sub(
        rf"{re.escape(var)}\s*:\s*{re.escape(token)}\s*;",
        "",
        css_no_comments,
        flags=re.IGNORECASE,
    ).lower()
    for token, var in (("#ff0000", "--error"), ("#be0000", "--warning"))
) and (
    re.search(r"--error:\s*#ff0000", css_no_comments, re.IGNORECASE) is not None
    and re.search(r"--warning:\s*#be0000", css_no_comments, re.IGNORECASE) is not None
)
conversation_colors_ok = (
    re.search(r"\.ai-panel-head h2\s*\{[^}]*color:\s*var\(--purple\)", css, re.S)
    is not None
    and re.search(
        r"(?:^|\n)\.ai-message-question\s*\{[^}]*color:\s*var\(--yellow\)",
        css,
        re.S,
    )
    is not None
    and re.search(
        r"(?:^|\n)\.ai-message-question\s*\{[^}]*border-left:\s*3px solid var\(--yellow\)",
        css,
        re.S,
    )
    is not None
)
answer_bullets_css_ok = all(
    re.search(
        rf"{re.escape(selector)}\s*\{{[^}}]*color:\s*var\(--attention-accent\)",
        css,
        re.S,
    )
    is not None
    for selector in (".ai-answer-list-item::before", ".ai-answer-bullet-label")
)
heading_colors_ok = (
    re.search(r"\.section-head h2\s*\{[^}]*color:\s*var\(--purple\)", css, re.S)
    is not None
    and re.search(
        r"\.chart-section-title\s*\{[^}]*color:\s*var\(--purple\)", css, re.S
    )
    is not None
    and re.search(r"\.chart-title\s*\{[^}]*color:\s*var\(--text\)", css, re.S)
    is not None
    and re.search(r"\.kpi-label\s*\{[^}]*color:\s*var\(--coral\)", css, re.S)
    is not None
    and re.search(r"\.insight-group-title\s*\{[^}]*color:\s*var\(--coral\)", css, re.S)
    is not None
)
semantic_colors_ok = (
    "--purple: #b58cf5" in css
    and "--ui-accent: var(--yellow)" in css
    and "--attention-accent: var(--orange)" in css
    and re.search(r"(?:^|\n)h1\s*\{[^}]*color:\s*var\(--purple\)", css, re.S)
    is not None
    and re.search(
        r"\n\.nav-section-title\s*\{[^}]*color:\s*var\(--purple\)", css, re.S
    )
    is not None
    and re.search(r"\.nav-link\.active\s*\{[^}]*color:\s*var\(--ui-accent\)", css, re.S)
    is not None
    and re.search(r"\.ai-send\s*\{[^}]*background:\s*var\(--ui-accent\)", css, re.S)
    is not None
    and re.search(r"\.ai-fab\s*\{[^}]*background:\s*var\(--ui-accent\)", css, re.S)
    is not None
    and re.search(
        r"\.status-chip--attention\s*\{[^}]*color:\s*var\(--orange\)", css, re.S
    )
    is not None
    and re.search(
        r"\.insight-item--attention\s+\.insight-severity-dot\s*\{[^}]*background:\s*var\(--orange\)",
        css,
        re.S,
    )
    is not None
    and re.search(r"\.kpi-card:nth-child", css) is None
)

# Data Quality dashboard view (diagnostics live only there).
quality_visible = not is_hidden(quality_dom, "quality-view")
quality_title_match = re.search(r'id="dashboard-title"[^>]*>(.*?)</h1>', quality_dom, re.S)
quality_title = strip_tags(quality_title_match.group(1)) if quality_title_match else ""
quality_kpi_labels = [
    strip_tags(m)
    for m in re.findall(r'<p class="kpi-label"[^>]*>(.*?)</p>', quality_dom, re.S)
]
quality_chart_cards = len(re.findall(r'class="card chart-card"', quality_dom))
quality_chart_sections = [
    strip_tags(m)
    for m in re.findall(
        r'<h3[^>]*class="chart-section-title"[^>]*>(.*?)</h3>', quality_dom, re.S
    )
]
quality_chart_questions = [
    strip_tags(m)
    for m in re.findall(
        r'<h3[^>]*class="chart-title chart-question"[^>]*>(.*?)</h3>',
        quality_dom,
        re.S,
    )
]
quality_details_collapsed = (
    re.search(r'<details[^>]*\bid="quality-view"[^>]*\bopen\b', quality_dom, re.S)
    is None
)
cleaning_tbody = re.search(
    r'<table id="cleaning-table">.*?<tbody>(.*?)</tbody>', quality_dom, re.S
)
profile_tbody = re.search(r'<table id="profile-table">.*?<tbody>(.*?)</tbody>', quality_dom, re.S)
quality_cleaning_rows = len(re.findall(r"<tr", cleaning_tbody.group(1))) if cleaning_tbody else 0
quality_profile_rows = len(re.findall(r"<tr", profile_tbody.group(1))) if profile_tbody else 0

# Settings -> Design view rendered in the browser (Dark default / Light option).
design_heading_match = re.search(
    r'<section class="settings-section"[^>]*>.*?<h2[^>]*>(.*?)</h2>',
    design_dom,
    re.S,
)
design_heading = strip_tags(design_heading_match.group(1)) if design_heading_match else ""
design_theme_values = []
for radio_tag in re.findall(r'<input[^>]*\btheme-radio\b[^>]*>', design_dom):
    value_match = re.search(r'value="([^"]+)"', radio_tag)
    if value_match:
        design_theme_values.append(value_match.group(1))
design_theme_labels = [
    strip_tags(m)
    for m in re.findall(r'<span[^>]*class="theme-option-title"[^>]*>(.*?)</span>', design_dom, re.S)
]

expected_sections = ["CEO", "Leaders", "Analyst/Scientist"]
expected_counts = ["2", "2", "5"]
expected_ids = [
    "ceo-executive-overview",
    "ceo-revenue-growth",
    "leaders-performance",
    "leaders-trends",
    "analyst-distributions",
    "analyst-correlations",
    "analyst-categories",
    "analyst-outliers",
    "analyst-data-quality",
]
expected_titles = [
    "Executive Overview",
    "Revenue & Growth",
    "Region & Category Performance",
    "Trends and Anomalies",
    "Distributions",
    "Correlations",
    "Categories",
    "Outliers",
    "Data Quality",
]
dark_tokens = ["#14110e", "#1f1b17", "#29241e", "#3a332b", "#f3eee7", "#ffc233"]
dark_ok = all(token in css_lower for token in dark_tokens)
light_tokens = [
    "#ededed",
    "#ffffff",
    "#f7f7f7",
    "#d6d3ce",
    "#1c1a17",
    "#6e6962",
    "#e0a800",
    "#7e57c2",
]
light_ok = 'html[data-theme="light"]' in css and all(
    token in css_lower for token in light_tokens
)
design_settings_ok = (
    re.search(r'id:\s*"design"', main_js) is not None
    and "settings-design-card" in main_js
    and "theme-options" in main_js
    and "theme-radio" in main_js
    and 'value: "dark"' in main_js
    and 'value: "light"' in main_js
    and "function applyTheme" in main_js
    and "document.documentElement.dataset.theme" in main_js
    and "company.theme" in main_js
    and 'localStorage.getItem("company.theme")' in index_html
    and 'document.documentElement.dataset.theme = savedTheme' in index_html
    and 'html[data-theme="light"]' in css
    and design_heading == "Design"
    and design_theme_values == ["dark", "light"]
    and design_theme_labels == ["Dark", "Light"]
)

metrics = {
    "screenshot": str(shot_path),
    "bytes": shot,
    "sections": section_titles,
    "section_counts": section_counts,
    "dashboard_ids": len(dashboard_ids),
    "dashboard_titles": dashboard_titles,
    "account": f"{account_id} · {account_role}",
    "active_dashboard": dashboard_title,
    "headline": headline,
    "status_chips": [
        {"label": label, "severity": severity}
        for label, severity in zip(chip_labels, chip_severities)
    ],
    "kpi_labels": kpi_labels,
    "kpi_values": kpi_values,
    "chart_takeaways": chart_takeaways,
    "chart_sections": chart_section_titles,
    "chart_section_counts": chart_section_counts,
    "chart_questions": chart_questions,
    "insight_groups": insight_groups,
    "insight_items": insight_item_count,
    "plotly_charts": plotly_charts,
    "plotly_svgs": svg_charts,
    "answer_chars": len(answer_text),
    "answer_head": answer_text[:120],
    "answer_bullet_items": answer_bullet_items,
    "answer_bullet_labels": answer_bullet_labels,
    "sources_line": sources_text,
    "questions": question_texts[-1:],
    "ai_bar_label": ai_bar_label,
    "ai_panel_title": ai_panel_title,
    "question_before_answer": question_before_answer,
    "conversation_badge_free": conversation_badge_free,
    "conversation_panel_hidden": conversation_panel_hidden,
    "ai_bar_hidden": ai_bar_hidden,
    "fab_hidden": fab_hidden,
    "input_enabled": input_enabled,
    "quality_view_hidden": quality_view_hidden,
    "counter": counter_text,
    "quality_dashboard_title": quality_title,
    "quality_visible": quality_visible,
    "quality_kpi_labels": quality_kpi_labels,
    "quality_chart_cards": quality_chart_cards,
    "quality_chart_sections": quality_chart_sections,
    "quality_chart_questions": quality_chart_questions,
    "quality_details_collapsed": quality_details_collapsed,
    "quality_cleaning_rows": quality_cleaning_rows,
    "quality_profile_rows": quality_profile_rows,
    "design_heading": design_heading,
    "design_theme_values": design_theme_values,
    "design_theme_labels": design_theme_labels,
    "dom_chart_cards": dom_chart_cards,
    "demo_charts": len(payload["charts"]),
    "dashboard_chart_counts": payload_dash_counts,
    "payload_missing_takeaways": payload_missing_takeaways,
    "descriptors_ok": descriptors_ok,
    "grouped_vs_spread_ok": grouped_vs_spread_ok,
    "single_color_ok": single_color_ok,
    "kpi_format_ok": kpi_format_ok,
    "reserved_red_ok": reserved_red_ok,
    "semantic_colors_ok": semantic_colors_ok,
    "conversation_colors_ok": conversation_colors_ok,
    "heading_colors_ok": heading_colors_ok,
    "answer_bullets_css_ok": answer_bullets_css_ok,
    "dark_tokens": dark_ok,
    "light_tokens": light_ok,
    "design_settings_ok": design_settings_ok,
    "error_banner_visible": error_open,
}
print("metrics: " + json.dumps(metrics, ensure_ascii=False))

failures = []
if not sidebar_html:
    failures.append("sidebar missing")
if "sidebar-dataset" in sidebar_html or "sidebar-new" in sidebar_html:
    failures.append("dataset item or new-demo button still in sidebar")
if "New demo dataset" in dom:
    failures.append("New demo dataset present")
if "Demo" in sidebar_text:
    failures.append("dataset name present in sidebar")
if section_titles != expected_sections:
    failures.append(f"sidebar sections {section_titles!r} != {expected_sections!r}")
if section_counts != expected_counts:
    failures.append(f"section counts {section_counts!r} != {expected_counts!r}")
if dashboard_ids != expected_ids:
    failures.append(f"dashboard ids {dashboard_ids!r}")
if dashboard_titles != expected_titles:
    failures.append(f"dashboard titles {dashboard_titles!r}")
if f"{account_id} · {account_role}" != "user1 · CEO":
    failures.append(f"account header {account_id!r} · {account_role!r}")
if dashboard_title != "Executive Overview":
    failures.append(f"active dashboard title {dashboard_title!r}")
if plotly_charts < 1 and svg_charts < 1:
    failures.append("no rendered Plotly chart for active dashboard")
if len(answer_text) < 20 or "Computing answer" in answer_text:
    failures.append(f"AI answer not populated: {answer_text!r}")
if answer_bullet_items < 2 or answer_bullet_labels < 2:
    failures.append(
        f"AI answer bullets missing: items={answer_bullet_items} labels={answer_bullet_labels}"
    )
if not answer_bullets_css_ok:
    failures.append("AI answer bullet styles missing orange attention markers")
if "questions used" not in counter_text or "5 remaining" not in counter_text:
    failures.append(f"question counter missing: {counter_text!r}")
if not dark_ok:
    failures.append("dark theme tokens missing in styles.css")
if not light_ok:
    failures.append("light theme tokens missing in styles.css")
if not design_settings_ok:
    failures.append("Design settings section / Dark-Light theme controls missing")
if error_open:
    failures.append("error banner is visible")

# Scan path checks
if not headline or len(headline) < 20:
    failures.append(f"headline missing or too short: {headline!r}")
if headline != expected_headline:
    failures.append(f"headline {headline!r} != payload {expected_headline!r}")
if not 1 <= len(chip_labels) <= 3:
    failures.append(f"status chips count {len(chip_labels)} not in 1..3")
if chip_labels != expected_chip_labels or chip_severities != expected_chip_severities:
    failures.append(
        f"status chips {chip_labels!r}/{chip_severities!r} != "
        f"payload {expected_chip_labels!r}/{expected_chip_severities!r}"
    )
if any(severity not in {"ok", "info", "attention"} for severity in chip_severities):
    failures.append(f"invalid chip severities: {chip_severities!r}")
if kpi_labels != expected_kpi_labels or not 3 <= len(kpi_labels) <= 4:
    failures.append(f"KPI labels {kpi_labels!r} != payload {expected_kpi_labels!r}")
if len(kpi_values) != len(kpi_labels) or any(not value.strip() for value in kpi_values):
    failures.append(f"KPI values {kpi_values!r} incomplete for {kpi_labels!r}")
if chart_takeaways != expected_takeaways:
    failures.append(f"chart takeaways {chart_takeaways!r} != payload {expected_takeaways!r}")
if any(len(text) < 10 or not re.search(r"\d", text) for text in chart_takeaways):
    failures.append(f"chart takeaway lacks a real-value sentence: {chart_takeaways!r}")
if chart_section_titles != expected_exec_sections:
    failures.append(
        f"chart section headings {chart_section_titles!r} != {expected_exec_sections!r}"
    )
if chart_section_counts != expected_exec_section_counts:
    failures.append(
        f"chart section counts {chart_section_counts!r} != {expected_exec_section_counts!r}"
    )
if chart_questions != expected_exec_questions:
    failures.append(f"chart questions {chart_questions!r} != {expected_exec_questions!r}")
dom_categories = sorted(group["category"] for group in insight_groups)
grouped_items = sum(group["items"] for group in insight_groups)
if dom_categories != expected_categories:
    failures.append(f"insight categories {dom_categories!r} != payload {expected_categories!r}")
if grouped_items != expected_insight_count or insight_item_count != expected_insight_count:
    failures.append(
        f"insight items dom={insight_item_count} grouped={grouped_items} "
        f"payload={expected_insight_count}"
    )
if not insight_severities or any(
    severity not in {"ok", "info", "attention"} for severity in insight_severities
):
    failures.append(f"invalid insight severities: {insight_severities!r}")

# Conversation and window controls checks
default_question = payload["ai"]["default_question"]
if not question_texts or question_texts[-1] != default_question:
    failures.append(f"asked question missing: {question_texts[-1:]!r}")
if ai_bar_label != "Ask AI":
    failures.append(f"AI bar label {ai_bar_label!r} != 'Ask AI'")
if ai_panel_title != "AI conversation":
    failures.append(f"AI panel title {ai_panel_title!r} != 'AI conversation'")
if not question_before_answer:
    failures.append("question is not rendered before its answer")
if not conversation_badge_free:
    failures.append("badge markup present in conversation messages")
if not sources_text or not sources_text.startswith("Based on:"):
    failures.append(f"sources line missing: {sources_text!r}")
if conversation_panel_hidden:
    failures.append("conversation panel should be expanded by default")
if ai_bar_hidden:
    failures.append("AI window bar should be visible by default")
if not fab_hidden:
    failures.append("FAB must be hidden while the conversation is expanded")
if not input_enabled:
    failures.append("AI input should be enabled after load")
if not quality_view_hidden:
    failures.append("quality view should be hidden on non-Data-Quality dashboards")

# Data Quality dashboard checks (diagnostics only there)
if quality_title != "Data Quality":
    failures.append(f"quality dashboard title {quality_title!r}")
if not quality_visible:
    failures.append("quality view hidden on Data Quality dashboard")
if quality_kpi_labels != quality_dash["kpi_labels"]:
    failures.append(
        f"quality KPI labels {quality_kpi_labels!r} != payload {quality_dash['kpi_labels']!r}"
    )
if quality_chart_cards != len(quality_dash["chart_ids"]):
    failures.append(
        f"quality dashboard rendered {quality_chart_cards} chart cards != {len(quality_dash['chart_ids'])}"
    )
if quality_chart_sections != expected_quality_sections:
    failures.append(
        f"quality chart sections {quality_chart_sections!r} != {expected_quality_sections!r}"
    )
if quality_chart_questions != expected_quality_questions:
    failures.append(
        f"quality chart questions {quality_chart_questions!r} != {expected_quality_questions!r}"
    )
if not quality_details_collapsed:
    failures.append("quality cleaning/profile details should start collapsed when charts exist")
if quality_cleaning_rows < 1:
    failures.append("quality cleaning log table has no rows")
if quality_profile_rows < 1:
    failures.append("quality column profile table has no rows")

# Final content contract checks
if len(payload["charts"]) != expected_demo_chart_count:
    failures.append(
        f"payload has {len(payload['charts'])} charts != {expected_demo_chart_count}"
    )
if payload_dash_counts != expected_dashboard_chart_counts:
    failures.append(
        f"dashboard chart counts {payload_dash_counts!r} != {expected_dashboard_chart_counts!r}"
    )
if set(payload_chart_ids) - payload_refs:
    failures.append(f"unreferenced charts: {sorted(set(payload_chart_ids) - payload_refs)!r}")
if payload_missing_takeaways:
    failures.append(f"payload charts missing takeaway: {payload_missing_takeaways!r}")
if not descriptors_ok:
    failures.append("chart question/section descriptors invalid or sections not contiguous")
if dom_chart_cards != len(exec_dash["chart_ids"]):
    failures.append(
        f"rendered chart cards {dom_chart_cards} != dashboard charts {len(exec_dash['chart_ids'])}"
    )
if not grouped_vs_spread_ok:
    failures.append("grouped box takeaway does not compare groups differently from spread")
if not single_color_ok:
    failures.append("chart palette/category-bar/heatmap markers missing in main.js")
if not kpi_format_ok:
    failures.append("KPI number formatting helpers or formatted KPI values missing")
if not reserved_red_ok:
    failures.append("reserved #ff0000/#be0000 tokens not limited to error/warning")
if not semantic_colors_ok:
    failures.append("semantic UI colors (yellow UI, orange attention, neutral KPIs) missing")
if not conversation_colors_ok:
    failures.append("conversation colors (purple title, yellow asked question) missing")
if not heading_colors_ok:
    failures.append("heading colors (purple titles, coral value/insight-group titles) missing")

if failures:
    for item in failures:
        print("FAIL:", item)
    sys.exit(1)
PY
echo "dashboard check PASS"
