"""Tests for the dashboard build output and static serving at /."""

import re
from pathlib import Path

from fastapi.testclient import TestClient

from company.api.app import create_app
from company.api.storage import InMemoryStore

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dashboard" / "dist"


def test_dashboard_build_output_exists():
    assert (DIST / "index.html").is_file(), (
        "dashboard/dist missing: run `cd dashboard && npm run build`"
    )
    assert (DIST / "styles.css").is_file()
    assert (DIST / "main.js").is_file()
    plotly = DIST / "vendor" / "plotly.min.js"
    assert plotly.is_file()
    assert plotly.stat().st_size > 100_000


def test_index_html_references_assets():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    assert "styles.css" in html
    assert "main.js" in html
    assert "vendor/plotly.min.js" in html


def test_app_serves_dashboard_at_root_and_api_still_wins(monkeypatch):
    monkeypatch.setenv("COMPANY_DASHBOARD_DIR", str(DIST))
    with TestClient(create_app(store=InMemoryStore())) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "text/html" in root.headers.get("content-type", "")
        assert "main.js" in root.text

        for asset in ("/styles.css", "/main.js", "/vendor/plotly.min.js"):
            resp = client.get(asset)
            assert resp.status_code == 200, asset

        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok", "version": "0.1.0"}

        demo = client.post("/api/datasets/demo", json={"seed": 42, "name": "demo"})
        assert demo.status_code == 201
        detail = client.get(f"/api/datasets/{demo.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["summary"]["chart_count"] >= 1


def test_root_without_dashboard_dir_is_defined(monkeypatch, tmp_path):
    monkeypatch.setenv("COMPANY_DASHBOARD_DIR", str(tmp_path / "missing-dist"))
    with TestClient(create_app(store=InMemoryStore())) as client:
        root = client.get("/")
        assert root.status_code in (200, 404)
        if root.status_code == 200:
            assert "application/json" in root.headers.get("content-type", "")
            assert isinstance(root.json(), dict)
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"


def test_dashboard_has_dark_theme_and_accounts_shell():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    js = (DIST / "main.js").read_text(encoding="utf-8")
    css = (DIST / "styles.css").read_text(encoding="utf-8")
    combined = f"{html}\n{js}"
    lower = combined.lower()

    # Sidebar, navbar, account menu and account settings/log out flows
    assert "sidebar" in lower
    assert "navbar" in lower or "topbar" in lower
    assert "account" in lower
    assert "settings" in lower
    assert "log out" in lower
    assert "x-company-account" in lower
    assert re.search(r"company\.account", js, re.IGNORECASE), "localStorage account key missing"

    # Look B dark warm tokens in the compiled CSS
    css_lower = css.lower()
    for token in ("#14110e", "#1f1b17", "#29241e", "#3a332b", "#f3eee7", "#ffc233"):
        assert token in css_lower, f"missing dark theme token {token}"


def test_dashboard_sidebar_dashboards_roles_and_scrollable_conversation():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    js = (DIST / "main.js").read_text(encoding="utf-8")
    css = (DIST / "styles.css").read_text(encoding="utf-8")

    # Sidebar hosts the decision-dashboard list, not a dataset item / new-demo button
    aside = re.search(r'<aside[^>]*id="sidebar".*?</aside>', html, re.DOTALL)
    assert aside, "sidebar markup missing"
    sidebar_html = aside.group(0)
    assert 'id="sidebar-nav"' in sidebar_html
    assert "dataset" not in sidebar_html.lower()
    assert "sidebar-dataset" not in html
    assert "sidebar-new" not in html
    assert "New demo dataset" not in html
    assert "New demo dataset" not in js

    # Sidebar is rendered dynamically from payload.dashboards grouped by section
    assert "sidebar-nav" in js
    assert "nav-section-title" in js
    assert "data-dashboard-id" in js
    assert "dashboards" in js
    # Role labels come from the API role_label (CEO / Leader / Data Analyst)
    assert "role_label" in js

    # Conversation list is bounded and scrollable
    block = re.search(r"\.ai-conversation\s*\{([^}]*)\}", css)
    assert block, "missing .ai-conversation CSS rule"
    body = block.group(1)
    assert "max-height" in body
    assert re.search(r"overflow-y\s*:\s*auto", body)


def test_dashboard_settings_view_contract():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    js = (DIST / "main.js").read_text(encoding="utf-8")
    css = (DIST / "styles.css").read_text(encoding="utf-8")
    combined = f"{html}\n{js}"

    # Full settings view replaces the old modal
    assert 'id="settings-view"' in html
    assert 'class="page settings-page"' in html
    assert 'id="settings-back-btn"' in html
    assert 'id="settings-page-title"' in html
    assert "Back to dashboards" in html
    assert 'id="settings-content"' in html
    for leftover in ("settings-overlay", "settings-modal", "settings-close", "modal-overlay"):
        assert leftover not in combined
        assert leftover not in css

    # Settings sections: account, ai-questions, design, data-workspace, about
    for section_id in ("account", "ai-questions", "design", "data-workspace", "about"):
        assert f'"{section_id}"' in js
    for label in ("Account", "AI & questions", "Design", "Data & workspace", "About"):
        assert label in js
    assert "data-settings-section" in js
    assert "settings-logout-btn" in js
    assert "Log out" in js
    assert "settings-back-btn" in js
    # URL state preserves view=settings + section=<id>
    assert 'params.set("view", "settings")' in js
    assert 'params.set("section", sectionId)' in js
    assert 'params.get("view") === "settings"' in js
    assert 'params.get("section")' in js

    # Sidebar section title matches the view title colour (--text), uniformly styled
    nav_title = re.search(r"\.nav-section-title\s*\{([^}]*)\}", css)
    assert nav_title, "missing .nav-section-title rule"
    assert re.search(r"color\s*:\s*var\(--purple\)", nav_title.group(1))
    view_title = re.search(r"(?:^|\n)h1\s*\{([^}]*)\}", css)
    assert view_title, "missing h1 rule"
    assert re.search(r"color\s*:\s*var\(--purple\)", view_title.group(1))
    assert "--purple: #b58cf5" in css
    assert "--ui-accent: var(--yellow)" in css
    nav_section = re.search(r"\.nav-section\s*\{([^}]*)\}", css)
    assert nav_section, "missing .nav-section rule"
    assert "border-left: 2px solid var(--sidebar-section-accent)" in nav_section.group(1)
    assert not re.search(r"\.nav-section--", css), "per-section colours must be removed"

    # Settings view styles exist
    for marker in (
        ".settings-back-btn",
        ".settings-section",
        ".settings-card",
        ".settings-list",
        ".settings-design-card",
        ".theme-options",
        ".theme-option",
        ".theme-radio",
    ):
        assert marker in css, f"missing {marker} style"

    # Design settings: Dark (default) / Light theme radio group persisted in localStorage;
    # light Look A tokens and light chart tokens are compiled, and the head script restores
    # the saved theme before first paint.
    assert "design" in js and "Design" in js
    assert "settings-design-card" in js and "theme-options" in js
    assert '"theme-radio"' in js and 'value: "dark"' in js and 'value: "light"' in js
    assert "Dark" in js and "Light" in js
    assert "function applyTheme" in js and "function currentChartTheme" in js
    assert "document.documentElement.dataset.theme" in js
    assert 'localStorage.getItem("company.theme")' in html
    assert 'document.documentElement.dataset.theme = savedTheme' in html
    assert 'html[data-theme="light"]' in css
    for token in (
        "#ededed",
        "#ffffff",
        "#f7f7f7",
        "#d6d3ce",
        "#1c1a17",
        "#6e6962",
        "#e0a800",
        "#7e57c2",
    ):
        assert token in css.lower(), f"missing light theme token {token}"
    assert 'palette: ["#E0A800", "#E8740C", "#D64545", "#7E57C2"]' in js


def test_dashboard_scan_path_contract():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    js = (DIST / "main.js").read_text(encoding="utf-8")
    css = (DIST / "styles.css").read_text(encoding="utf-8")

    # Scan-path order in markup: title/description -> headline -> chips -> KPIs
    # -> charts/quality view -> grouped insights.
    ordered = [
        'id="dashboard-title"',
        'id="dashboard-description"',
        'id="dashboard-headline"',
        'id="status-chips"',
        'id="kpi-grid"',
        'id="dashboard-charts"',
        'id="quality-view"',
        'id="insights-groups"',
    ]
    for marker in ordered:
        assert marker in html, f"missing scan-path marker {marker}"
    positions = [html.index(marker) for marker in ordered]
    assert positions == sorted(positions), "scan-path sections out of order"

    # Generic stat row / full key-value grid removed from the main view.
    for legacy in ("stats-grid", "stat-card", "stat-grid", "key-value-grid"):
        assert legacy not in html, f"legacy {legacy} markup returned"
        assert legacy not in js, f"legacy {legacy} script marker returned"

    # KPI cards come from kpi_labels (diagnostics only as Data Quality fallback).
    kpi_start = js.index("function selectKpis")
    kpi_body = js[kpi_start : kpi_start + 2600]
    assert "kpi_labels" in kpi_body
    assert "diagnosticKpis" in kpi_body
    assert 'createEl("article", "card kpi-card")' in js
    assert 'createEl("p", "kpi-label", kv.label)' in js
    assert "kpi-caption" in js
    assert ".kpi-card" in css

    # Headline, status chips, chart takeaways, grouped insights.
    assert "renderDashboardHero" in js
    assert "status_chips" in js and "status-chip--" in js
    assert ".status-chip" in css and ".status-chip--attention" in css
    assert "chart-takeaway" in js and "chart.takeaway" in js
    takeaway_css = re.search(r"\.chart-takeaway\s*\{", css)
    assert takeaway_css, "missing .chart-takeaway style"
    for category in ("trend", "outlier", "correlation", "concentration", "quality", "summary"):
        assert f'category: "{category}"' in js
    assert "insight-group-card" in js and "insight-item--" in js
    assert "dataset.category" in js
    assert "insight_items" in js and "insights-groups" in html
    assert ".insight-group-card" in css and ".insight-severity-dot" in css

    # Diagnostics (cleaning log, column profile, diagnostic KPIs) only on the
    # Data Quality dashboard; other dashboards hide the quality view.
    render_start = js.index("async function renderActiveDashboard")
    render_end = js.find("\nfunction ", render_start + 1)
    render_body = js[render_start : render_end if render_end != -1 else len(js)]
    assert 'dashboard.id === "analyst-data-quality"' in render_body
    assert "qualityView.hidden = false" in render_body
    assert "qualityView.hidden = true" in render_body
    assert "qualityView.open = !hasCharts" in render_body
    assert "quality-view" in html and "cleaning-table" in html and "profile-table" in html
    assert ".quality-card" in css and ".quality-note" in css

    # Chart cards are question-led and grouped under section headings.
    assert "chart.question" in js and "chart.section" in js
    assert "chartQuestionTitle" in js and "chartSectionTitle" in js
    assert '"chart-title chart-question"' in js
    assert "chart-section-title" in js and "chart-section-count" in js
    assert "chart-technical-title" in js and "chart-plot" in js
    assert ".chart-section" in css and ".chart-section-head" in css
    assert ".chart-section-title" in css and ".chart-section-count" in css
    assert ".chart-section-grid" in css and ".chart-question" in css
    assert ".chart-technical-title" in css


def test_dashboard_conversation_layout_and_window_controls():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    js = (DIST / "main.js").read_text(encoding="utf-8")
    css = (DIST / "styles.css").read_text(encoding="utf-8")
    combined = f"{html}\n{js}"

    # No badge markup / legacy answer-card markup in the conversation.
    for removed in (
        "badge-default",
        "badge-grounded",
        "badge-ungrounded",
        "badge-row",
        "Not grounded",
        "ai-answer-card",
        "ai-msg-qtext",
    ):
        assert removed not in combined, f"removed conversation marker present: {removed}"

    # Question is prominent first, then the prose answer and subdued sources line.
    assert "ai-message-question" in js and ".ai-message-question" in css
    assert "ai-message-answer" in js
    assert js.index("ai-message-question") < js.index("ai-message-answer")
    assert "article.append(questionBlock, answerWrap)" in js
    assert "ai-sources-line" in js
    assert ".ai-sources-line" in css
    assert "renderAnswerProse" in js and "ai-answer-paragraph" in js
    # Multi-fact answers render as bullet lists with orange label/lead emphasis.
    assert "ai-answer-list" in js and "ai-answer-list-item" in js
    assert "ai-answer-bullet-label" in js and "ai-answer-bullet-value" in js
    for selector in (".ai-answer-list-item::before", ".ai-answer-bullet-label"):
        block = re.search(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", css, re.S)
        assert block and re.search(r"color:\s*var\(--attention-accent\)", block.group(1))
    # Question block is prominent yellow; conversation title is purple.
    question_css = re.search(
        r"(?:^|\n)\.ai-message-question\s*\{([^}]*)\}", css, re.S
    )
    assert question_css and re.search(r"font-weight:\s*600", question_css.group(1))
    assert re.search(r"color:\s*var\(--yellow\)", question_css.group(1))
    assert re.search(r"border-left:\s*3px solid var\(--yellow\)", question_css.group(1))
    panel_css = re.search(r"\.ai-panel-head h2\s*\{([^}]*)\}", css, re.S)
    assert panel_css and re.search(r"color:\s*var\(--purple\)", panel_css.group(1))
    assert ">Ask AI</label>" in html
    assert "Ask the data" not in combined

    # Window controls: chevron collapses conversation only; a separate hide
    # control hides the whole window and only then reveals the FAB.
    for control_id in ("ai-bar-collapse", "ai-window-expand", "ai-window-hide"):
        assert f'id="{control_id}"' in html
    assert 'aria-label="Collapse conversation"' in html
    assert 'aria-label="Hide conversation and input window"' in html
    fab_match = re.search(r"<button[^>]*id=\"ai-fab\"[^>]*>", html, re.S)
    assert fab_match, "missing ai-fab control"
    assert re.search(r"\bhidden\b", fab_match.group(0)), "FAB must start hidden"

    def fn_body(name):
        start = js.index(f"function {name}")
        end = js.find("\nfunction ", start + 1)
        return js[start : end if end != -1 else len(js)]

    visibility = fn_body("applyAiWindowVisibility")
    assert "panel.hidden = conversationCollapsed;" in visibility
    assert "bar.hidden = aiWindowHidden;" in visibility
    assert "fab.hidden = !aiWindowHidden;" in visibility

    collapse_body = fn_body("setConversationCollapsed")
    assert "aiWindowHidden =" not in collapse_body
    assert "fab.hidden" not in collapse_body
    assert "bar.hidden" not in collapse_body

    hide_body = fn_body("setAiWindowHidden")
    assert "aiWindowHidden = hidden" in hide_body

    show_body = fn_body("showFullAiWindow")
    assert "aiWindowHidden = false" in show_body
    assert "conversationCollapsed = false" in show_body

    wiring = fn_body("setupAiBarCollapse")
    assert 'byId("ai-bar-collapse").addEventListener("click"' in wiring
    assert "setConversationCollapsed(true)" in wiring
    assert 'byId("ai-window-hide").addEventListener("click"' in wiring
    assert "setAiWindowHidden(true)" in wiring
    assert 'byId("ai-fab").addEventListener("click"' in wiring
    assert "showFullAiWindow()" in wiring
    assert 'body.classList.toggle("ai-bar-collapsed", conversationCollapsed)' in js
    assert 'body.classList.toggle("ai-window-hidden", aiWindowHidden)' in js

    # CSS: hidden attribute respected, collapsed body leaves input row usable,
    # and the FAB is a bottom-right round button.
    assert re.search(r"\[hidden\]\s*\{[^}]*display:\s*none\s*!important", css, re.S)
    assert "body.ai-bar-collapsed" in css
    assert "body.ai-window-hidden" in css
    fab_css = re.search(r"\n\.ai-fab\s*\{([^}]*)\}", css, re.S)
    assert fab_css
    fab_body = fab_css.group(1)
    assert "position: fixed" in fab_body
    assert "right: 24px" in fab_body and "bottom: 24px" in fab_body
    assert "border-radius: 50%" in fab_body


def test_dashboard_color_restraint_and_single_color_charts():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    js = (DIST / "main.js").read_text(encoding="utf-8")
    css = (DIST / "styles.css").read_text(encoding="utf-8")

    # #FF0000 / #BE0000 are reserved error/warning tokens only (comments aside),
    # declared once per theme block (dark default + Look A light) and used nowhere else.
    css_no_comments = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for token, var in (("#ff0000", "--error"), ("#be0000", "--warning")):
        assert len(re.findall(re.escape(token), css_no_comments, re.IGNORECASE)) >= 2, (
            f"{token} must be declared in both theme blocks"
        )
        assert token not in js.lower() and token not in html.lower()
        residual = re.sub(
            rf"{re.escape(var)}\s*:\s*{re.escape(token)}\s*;",
            "",
            css_no_comments,
            flags=re.IGNORECASE,
        )
        assert token not in residual.lower(), f"{token} used outside {var}"
    assert re.search(r"--error:\s*#ff0000", css_no_comments, re.IGNORECASE)
    assert re.search(r"--warning:\s*#be0000", css_no_comments, re.IGNORECASE)
    light_start = css_no_comments.index('html[data-theme="light"]')
    dark_block = css_no_comments[:light_start].lower()
    light_block = css_no_comments[light_start:].lower()
    assert "--error: #ff0000" in dark_block and "--warning: #be0000" in dark_block
    assert "--error: #ff0000" in light_block and "--warning: #be0000" in light_block

    # No decorative rotating accent borders on KPI tiles or insight groups.
    kpi_card = re.search(r"\.kpi-card\s*\{([^}]*)\}", css, re.S)
    assert kpi_card, "missing .kpi-card style"
    assert "border-left" not in kpi_card.group(1)
    assert not re.search(r"\.kpi-card:nth-child", css)
    assert not re.search(r"\.insight-group-card:nth-child", css)
    assert not re.search(r"\.insight-item:nth-child", css)

    # Semantic UI colors: purple page/sidebar titles; yellow for interaction
    # (active nav, Send/FAB, links/focus); orange only for attention
    # (chips/insight markers); neutral cards/KPI tiles.
    assert "--ui-accent: var(--yellow)" in css
    assert "--attention-accent: var(--orange)" in css
    assert re.search(r"(?:^|\n)h1\s*\{[^}]*color:\s*var\(--purple\)", css, re.S)
    assert re.search(
        r"\n\.nav-section-title\s*\{[^}]*color:\s*var\(--purple\)", css, re.S
    )
    assert re.search(r"\.nav-link\.active\s*\{[^}]*color:\s*var\(--ui-accent\)", css, re.S)
    assert re.search(r"\.ai-send\s*\{[^}]*background:\s*var\(--ui-accent\)", css, re.S)
    assert re.search(r"\.ai-fab\s*\{[^}]*background:\s*var\(--ui-accent\)", css, re.S)
    assert re.search(
        r"\.status-chip--attention\s*\{[^}]*color:\s*var\(--orange\)", css, re.S
    )
    assert re.search(
        r"\.insight-item--attention\s+\.insight-severity-dot\s*\{[^}]*background:\s*var\(--orange\)",
        css,
        re.S,
    )
    # Section/title-level headings are purple; question-led chart cards use text;
    # value-container/insight-group titles are coral.
    assert re.search(r"\.section-head h2\s*\{[^}]*color:\s*var\(--purple\)", css, re.S)
    assert re.search(
        r"\.chart-section-title\s*\{[^}]*color:\s*var\(--purple\)", css, re.S
    )
    assert re.search(r"\.chart-title\s*\{[^}]*color:\s*var\(--text\)", css, re.S)
    assert re.search(
        r"\.quality-card-head h3\s*\{[^}]*color:\s*var\(--purple\)", css, re.S
    )
    assert re.search(r"\.kpi-label\s*\{[^}]*color:\s*var\(--coral\)", css, re.S)
    assert re.search(
        r"\.insight-group-title\s*\{[^}]*color:\s*var\(--coral\)", css, re.S
    )

    # Charts are colored functionally in both themes: palette rotates per chart,
    # category bars use per-point palette colors, heatmaps run purple -> neutral
    # -> yellow -> coral.
    assert 'palette: ["#FFC233", "#FF8A3D", "#E8644A", "#B58CF5"]' in js
    assert 'palette: ["#E0A800", "#E8740C", "#D64545", "#7E57C2"]' in js
    assert "const singleSeries = traceCount <= 1;" in js
    assert "function paletteColorAt(index, offset = 0)" in js
    assert "paletteColorAt(0, offset)" in js and "paletteColorAt(traceIndex, offset)" in js
    assert "const categoryBars = singleSeries &&" in js
    assert "xValues.map((_, index) => paletteColorAt(index, offset))" in js
    for marker in (
        '[0, "#9270D0"]',
        '[0.35, "#A89F93"]',
        '[0.75, "#FFC233"]',
        '[1, "#E8644A"]',
        '[0, "#7E57C2"]',
        '[0.35, "#A98BD8"]',
        '[0.75, "#E0A800"]',
        '[1, "#D64545"]',
    ):
        assert marker in js, f"chart theme colorscale missing {marker}"

    # KPI number formatting: separators + percent formatting helpers.
    assert "function formatNumber(value, maxFractionDigits = 2)" in js
    assert 'toLocaleString("en-US"' in js
    assert "function formatKpiDisplay(value, unit)" in js
    assert 'unitText === "%"' in js
    assert "`${formatNumber(value, 1)}%`" in js
