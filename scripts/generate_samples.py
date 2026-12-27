#!/usr/bin/env python3
"""Generate deterministic sample datasets for end-to-end pipeline checks."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "samples"

PRODUCTS: list[tuple[str, str, float]] = [
    ("Aurora Desk Lamp", "Office", 49.00),
    ("Nimbus Wireless Mouse", "Electronics", 24.50),
    ("Vertex Laptop Stand", "Office", 39.00),
    ("Halo Bluetooth Speaker", "Electronics", 64.00),
    ("Orbit Notebook Set", "Stationery", 12.00),
    ("Slate Monitor Riser", "Office", 54.00),
    ("Pulse USB-C Hub", "Electronics", 45.00),
    ("Trail Insulated Bottle", "Lifestyle", 28.00),
]
REGIONS = ["North", "South", "East", "West", "Central"]


def _random_dates(
    rng: np.random.Generator, start: str, days: int, size: int
) -> np.ndarray:
    base = pd.Timestamp(start)
    offsets = rng.integers(0, days, size=size)
    return np.array(
        [(base + pd.Timedelta(days=int(offset))).strftime("%Y-%m-%d") for offset in offsets],
        dtype=object,
    )


def _sales_frame(
    n: int,
    *,
    seed: int,
    start: str = "2025-01-01",
    days: int = 180,
    first_order_id: int = 10001,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    product_indices = rng.integers(0, len(PRODUCTS), size=n)
    regions = rng.choice(REGIONS, size=n, p=[0.22, 0.20, 0.19, 0.25, 0.14])
    units = rng.integers(1, 31, size=n)
    base_prices = np.array([PRODUCTS[int(index)][2] for index in product_indices])
    unit_prices = np.round(base_prices * rng.uniform(0.97, 1.03, size=n), 2)
    revenue = np.round(units * unit_prices * rng.uniform(0.95, 1.03, size=n), 2)
    return pd.DataFrame(
        {
            "order_id": np.arange(first_order_id, first_order_id + n),
            "date": _random_dates(rng, start, days, n),
            "region": regions,
            "product": [PRODUCTS[int(index)][0] for index in product_indices],
            "category": [PRODUCTS[int(index)][1] for index in product_indices],
            "units": units,
            "unit_price": unit_prices,
            "revenue": revenue,
        }
    )


def build_sales_clean() -> pd.DataFrame:
    df = _sales_frame(244, seed=101, start="2025-01-01", days=181)
    # Small realistic dirt: whitespace, casing noise, and a few exact duplicates.
    df.loc[3, "region"] = " North "
    df.loc[17, "product"] = " Aurora Desk Lamp "
    df.loc[29, "category"] = "Office "
    df.loc[44, "region"] = "west"
    df.loc[68, "product"] = "nimbus wireless mouse"

    duplicates = df.iloc[50:56].copy()
    df = pd.concat([df, duplicates], ignore_index=True)
    return df.sample(frac=1.0, random_state=7).reset_index(drop=True)


def build_support_tickets() -> pd.DataFrame:
    rng = np.random.default_rng(202)
    n_base = 186
    priorities = rng.choice(
        ["Low", "Medium", "High", "Urgent"], size=n_base, p=[0.30, 0.35, 0.25, 0.10]
    )
    channels = rng.choice(
        ["Email", "Phone", "Chat", "Web"],
        size=n_base,
        p=[0.35, 0.20, 0.30, 0.15],
    )
    teams = rng.choice(
        ["Tier 1 Support", "Tier 2 Support", "Billing", "Technical", "Onboarding"],
        size=n_base,
        p=[0.28, 0.24, 0.16, 0.20, 0.12],
    )
    resolve_loc = pd.Series(priorities).map(
        {"Low": 36.0, "Medium": 20.0, "High": 8.0, "Urgent": 3.0}
    ).to_numpy(dtype=float)
    resolve_hours = np.round(
        np.clip(rng.gamma(shape=3.0, scale=resolve_loc / 3.0), 0.25, 120.0), 2
    )
    csat = rng.integers(1, 6, size=n_base).astype(float)
    csat[rng.random(n_base) < 0.14] = np.nan

    df = pd.DataFrame(
        {
            "ticket_id": [f"TCK-{3001 + index}" for index in range(n_base)],
            "created_date": _random_dates(rng, "2025-01-01", 181, n_base),
            "channel": channels.astype(object),
            "priority": priorities.astype(object),
            "team": teams.astype(object),
            "resolve_hours": resolve_hours.astype(object),
            "csat": csat.astype(object),
        }
    )

    # Missing values in date and resolution columns.
    df.loc[20, "created_date"] = np.nan
    df.loc[91, "created_date"] = np.nan
    for index in (12, 57, 118, 145):
        df.loc[index, "resolve_hours"] = np.nan

    # Whitespace and casing noise in text columns.
    for index in (5, 33, 77):
        df.loc[index, "channel"] = f"  {df.loc[index, 'channel']}  "
    for index in (8, 22, 60, 101):
        df.loc[index, "priority"] = f" {str(df.loc[index, 'priority']).lower()} "
    for index in (14, 48, 99):
        df.loc[index, "team"] = f"{df.loc[index, 'team']} "

    # Exact duplicate tickets.
    duplicates = df.iloc[110:118].copy()
    df = pd.concat([df, duplicates], ignore_index=True)

    # Deliberately invalid entries for cleaning rules.
    dirty = pd.DataFrame(
        [
            {
                "ticket_id": "TCK-3201",
                "created_date": "2025-13-40",
                "channel": "Email",
                "priority": "High",
                "team": "Technical",
                "resolve_hours": 12.5,
                "csat": 4.0,
            },
            {
                "ticket_id": "TCK-3202",
                "created_date": "not-a-date",
                "channel": "Phone",
                "priority": "Medium",
                "team": "Billing",
                "resolve_hours": "N/A",
                "csat": 3.0,
            },
            {
                "ticket_id": "TCK-3203",
                "created_date": "2025-04-31",
                "channel": " Chat ",
                "priority": " high ",
                "team": "Tier 1 Support",
                "resolve_hours": "fast",
                "csat": 5.0,
            },
            {
                "ticket_id": "TCK-3204",
                "created_date": "2025-03-14",
                "channel": "Web",
                "priority": "URGENT",
                "team": "Onboarding",
                "resolve_hours": "pending",
                "csat": "",
            },
            {
                "ticket_id": "TCK-3205",
                "created_date": "2025-05-02",
                "channel": "",
                "priority": "Low",
                "team": "  Tier 2 Support  ",
                "resolve_hours": 24.0,
                "csat": 2.0,
            },
            {
                "ticket_id": "TCK-3206",
                "created_date": "2025-06-31",
                "channel": "Phone",
                "priority": "High",
                "team": "Billing",
                "resolve_hours": np.nan,
                "csat": np.nan,
            },
        ]
    )
    df = pd.concat([df, dirty], ignore_index=True)
    return df.sample(frac=1.0, random_state=11).reset_index(drop=True)


def build_marketing_campaigns() -> pd.DataFrame:
    rng = np.random.default_rng(303)
    n = 120
    campaigns = rng.choice(
        [
            "Spring Launch",
            "Always-On Search",
            "Retargeting Q2",
            "Partner Push",
            "Brand Awareness",
            "Email Nurture",
        ],
        size=n,
        p=[0.20, 0.22, 0.16, 0.14, 0.14, 0.14],
    )
    channels = rng.choice(
        ["Search", "Social", "Email", "Display", "Partner"],
        size=n,
        p=[0.25, 0.25, 0.18, 0.17, 0.15],
    )
    spend = np.round(rng.uniform(300.0, 12000.0, size=n), 2)
    impressions = rng.integers(5000, 350000, size=n)
    clicks = np.round(impressions * rng.uniform(0.01, 0.09, size=n)).astype(int)
    conversions = np.round(clicks * rng.uniform(0.02, 0.12, size=n)).astype(int)
    revenue = np.round(
        conversions * rng.uniform(35.0, 180.0, size=n) + rng.uniform(0, 400, size=n), 2
    )

    df = pd.DataFrame(
        {
            "campaign": campaigns.astype(object),
            "start_date": _random_dates(rng, "2025-01-01", 181, n),
            "channel": channels.astype(object),
            "spend": spend.astype(object),
            "impressions": impressions.astype(object),
            "clicks": clicks.astype(object),
            "conversions": conversions.astype(object),
            "revenue": revenue.astype(object),
        }
    )

    # Mixed-type / dirty values for type coercion.
    df.loc[7, "spend"] = "$1,250.00"
    df.loc[55, "spend"] = "N/A"
    df.loc[71, "spend"] = " 980 "
    df.loc[33, "impressions"] = "12k"
    df.loc[88, "clicks"] = np.nan
    df.loc[104, "conversions"] = "pending"
    df.loc[19, "revenue"] = "n/a"
    df.loc[12, "channel"] = np.nan
    df.loc[44, "channel"] = " email "
    df.loc[26, "campaign"] = "Spring Launch "
    df.loc[90, "start_date"] = "2025/04/15"
    return df


def build_messy_sales() -> pd.DataFrame:
    df = _sales_frame(140, seed=404, start="2024-10-01", days=184, first_order_id=5001)
    for column in ("units", "unit_price", "revenue"):
        df[column] = df[column].astype(object)

    # Inconsistent casing and whitespace.
    dirty_text = {
        (2, "region"): " north ",
        (5, "region"): "WEST",
        (9, "region"): "South ",
        (13, "region"): "east",
        (21, "category"): "office",
        (24, "category"): " ELECTRONICS ",
        (27, "product"): "AURORA DESK LAMP",
        (31, "product"): "nimbus wireless mouse ",
        (35, "category"): "lifestyle",
        (39, "region"): "Central  ",
        (43, "product"): "  Orbit Notebook Set  ",
    }
    for (row, column), value in dirty_text.items():
        df.loc[row, column] = value

    # Empty strings and N/A placeholders.
    df.loc[10, "region"] = ""
    df.loc[20, "product"] = "   "
    df.loc[30, "category"] = ""
    df.loc[45, "unit_price"] = "N/A"
    df.loc[46, "revenue"] = "N/A"
    df.loc[47, "units"] = ""

    # Invalid numeric strings.
    df.loc[50, "units"] = "two"
    df.loc[51, "units"] = "abc"
    df.loc[52, "units"] = "?"
    df.loc[53, "unit_price"] = "$12.50"
    df.loc[54, "unit_price"] = "free"
    df.loc[55, "revenue"] = "TBD"
    df.loc[56, "revenue"] = "-"

    # Invalid date strings.
    for row, value in {
        60: "2025-02-30",
        61: "31/31/2025",
        62: "not-a-date",
        63: "TBD",
        64: "2025-13-01",
    }.items():
        df.loc[row, "date"] = value

    # Exact duplicate rows (some carry dirt).
    duplicates = df.iloc[:20].copy()
    df = pd.concat([df, duplicates], ignore_index=True)
    return df.sample(frac=1.0, random_state=13).reset_index(drop=True)


def build_all_categorical() -> pd.DataFrame:
    rng = np.random.default_rng(505)
    n = 60
    df = pd.DataFrame(
        {
            "response_id": [f"R-{1001 + index}" for index in range(n)],
            "customer_segment": rng.choice(
                ["Enterprise", "Mid-Market", "SMB", "Consumer"],
                size=n,
                p=[0.18, 0.25, 0.32, 0.25],
            ),
            "region": rng.choice(REGIONS, size=n, p=[0.22, 0.20, 0.19, 0.25, 0.14]),
            "feedback_topic": rng.choice(
                ["Onboarding", "Pricing", "Reliability", "Support", "Features", "Billing"],
                size=n,
                p=[0.14, 0.20, 0.18, 0.20, 0.16, 0.12],
            ),
            "sentiment": rng.choice(
                ["Positive", "Neutral", "Negative"], size=n, p=[0.55, 0.28, 0.17]
            ),
        }
    )
    df["feedback_topic"] = df["feedback_topic"].astype(object)
    df.loc[12, "feedback_topic"] = ""
    df.loc[37, "feedback_topic"] = np.nan
    df.loc[8, "sentiment"] = " Positive "
    return df


def build_tiny() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": [
                "2025-01-01",
                "2025-01-02",
                "2025-01-03",
                "2025-01-04",
                "2025-01-05",
                "2025-01-06",
            ],
            "region": ["North", "South", "North", "East", "West", "South"],
            "product": [
                "Aurora Desk Lamp",
                "Nimbus Wireless Mouse",
                "Orbit Notebook Set",
                "Halo Bluetooth Speaker",
                "Trail Insulated Bottle",
                "Pulse USB-C Hub",
            ],
            "revenue": [980.00, 490.00, 144.00, 640.00, 336.00, 405.00],
        }
    )


def build_sales_q1_xlsx() -> pd.DataFrame:
    df = _sales_frame(90, seed=606, start="2025-01-01", days=90, first_order_id=7001)
    df["date"] = pd.to_datetime(df["date"])
    return df


def _write_csv(name: str, df: pd.DataFrame) -> Path:
    path = OUT_DIR / name
    df.to_csv(path, index=False)
    return path


def _write_xlsx(name: str, df: pd.DataFrame) -> Path:
    path = OUT_DIR / name
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="sales_q1")
    return path


def _actual_shape(path: Path) -> tuple[int, int]:
    if path.suffix.lower() == ".xlsx":
        frame = pd.read_excel(path, engine="openpyxl")
    else:
        frame = pd.read_csv(path)
    return int(frame.shape[0]), int(frame.shape[1])


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    datasets = [
        (
            "sales_clean.csv",
            "Business sales",
            "Clean-ish sales rows with whitespace/casing noise and exact duplicates; "
            "validates the main KPI/chart/dashboard flow.",
            build_sales_clean,
            "csv",
        ),
        (
            "support_tickets.csv",
            "Support operations",
            "Tickets with missing values, duplicates, invalid numbers/dates, and whitespace; "
            "validates service metrics and date coercion.",
            build_support_tickets,
            "csv",
        ),
        (
            "marketing_campaigns.csv",
            "Marketing",
            "Campaign funnel data with mixed numeric/text values and currency strings; "
            "validates type coercion and funnel charts.",
            build_marketing_campaigns,
            "csv",
        ),
        (
            "messy_sales.csv",
            "Business sales (dirty)",
            "Deliberately dirty sales data with empty/N/A values, duplicates, invalid "
            "numbers/dates, and inconsistent casing; validates cleaning-log rules.",
            build_messy_sales,
            "csv",
        ),
        (
            "all_categorical.csv",
            "Survey / text only",
            "Only text/categorical columns with no numeric or date fields; validates "
            "graceful categorical-only analysis and charts.",
            build_all_categorical,
            "csv",
        ),
        (
            "tiny.csv",
            "Small sales",
            "Six-row sales table with a few columns; validates graceful small-sample behavior.",
            build_tiny,
            "csv",
        ),
        (
            "sales_q1.xlsx",
            "Excel sales workbook",
            "Q1 sales-style workbook with native date cells; validates XLSX ingestion "
            "through openpyxl.",
            build_sales_q1_xlsx,
            "xlsx",
        ),
    ]

    rows_for_readme: list[tuple[str, str, int, int, str]] = []
    for filename, domain, description, builder, kind in datasets:
        frame = builder()
        path = OUT_DIR / filename
        if kind == "xlsx":
            _write_xlsx(filename, frame)
        else:
            _write_csv(filename, frame)
        rows, columns = _actual_shape(path)
        rows_for_readme.append((filename, domain, rows, columns, description))

    readme_lines = [
        "# Generated sample datasets",
        "",
        "Deterministic files generated by `scripts/generate_samples.py` with fixed seeds.",
        "Regenerate from the repository root with:",
        "",
        "```bash",
        "uv run python scripts/generate_samples.py",
        "```",
        "",
        "| File | Domain | Rows | Columns | What it tests |",
        "|---|---|---:|---:|---|",
    ]
    for filename, domain, rows, columns, description in rows_for_readme:
        readme_lines.append(f"| `{filename}` | {domain} | {rows} | {columns} | {description} |")
    readme_lines.append("")
    (OUT_DIR / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")

    for filename, _, rows, columns, _ in rows_for_readme:
        print(f"{filename}: {rows} rows x {columns} columns")


if __name__ == "__main__":
    main()
