"""Deterministic seeded demo sales data (with deliberate dirt for cleaning)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

_REGIONS = ["North", "South", "East", "West"]
_PRODUCTS: dict[str, str] = {
    "Widget": "Hardware",
    "Gadget": "Hardware",
    "Sensor": "Hardware",
    "Cable": "Hardware",
    "License": "Software",
    "Support Plan": "Services",
    "Training": "Services",
}
_BASE_PRICES = np.array([24.5, 39.0, 89.0, 8.5, 199.0, 149.0, 320.0])
_BAD_DATES = ["2024-02-30", "not-a-date", "2024-13-01"]


def _inject_dirt(frame: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Add whitespace, empty strings, invalid values and missing cells in place."""
    n = len(frame)

    # -- whitespace and empty strings in text columns ---------------------
    for col, (n_pad, n_empty) in {
        "region": (4, 3),
        "product": (3, 2),
        "category": (3, 2),
    }.items():
        idx = rng.choice(n, size=n_pad + n_empty, replace=False)
        vals = frame[col].to_numpy(dtype=object, copy=True)
        for i in idx[:n_pad]:
            vals[i] = f" {vals[i]}" if rng.random() < 0.5 else f"{vals[i]} "
        for i in idx[n_pad:]:
            vals[i] = ""
        frame[col] = vals

    # -- invalid numeric strings and missing values ------------------------
    frame["units"] = frame["units"].astype(object)
    idx = rng.choice(n, size=8, replace=False)
    vals = frame["units"].to_numpy(dtype=object, copy=True)
    for i in idx[:5]:
        vals[i] = np.nan
    for i in idx[5:]:
        vals[i] = "N/A"
    frame["units"] = vals

    frame["unit_price"] = frame["unit_price"].astype(object)
    idx = rng.choice(n, size=6, replace=False)
    vals = frame["unit_price"].to_numpy(dtype=object, copy=True)
    for i in idx[:4]:
        vals[i] = np.nan
    for i in idx[4:]:
        vals[i] = "unknown"
    frame["unit_price"] = vals

    frame["revenue"] = frame["revenue"].astype(object)
    idx = rng.choice(n, size=8, replace=False)
    vals = frame["revenue"].to_numpy(dtype=object, copy=True)
    for i in idx[:6]:
        vals[i] = np.nan
    for i in idx[6:]:
        vals[i] = ""
    frame["revenue"] = vals

    # -- invalid date strings ---------------------------------------------
    idx = rng.choice(n, size=len(_BAD_DATES), replace=False)
    vals = frame["date"].to_numpy(dtype=object, copy=True)
    for i, bad in zip(idx, _BAD_DATES, strict=True):
        vals[i] = bad
    frame["date"] = vals

    # -- exact duplicate rows ---------------------------------------------
    dup_idx = rng.choice(n, size=6, replace=False)
    frame = pd.concat([frame, frame.iloc[dup_idx]], ignore_index=True)

    # Shuffle deterministically so duplicates are not adjacent.
    order = rng.permutation(len(frame))
    return frame.iloc[order].reset_index(drop=True)


def generate_demo_frame(seed: int = 42) -> pd.DataFrame:
    """Build ~300 rows of realistic sales data with deliberate dirty rows.

    Same seed always produces an identical frame. Dirty content includes
    leading/trailing whitespace, empty strings, exact duplicate rows, missing
    numeric values and invalid numeric/date strings.
    """
    rng = np.random.default_rng(seed)
    n_base = 294
    product_idx = rng.integers(0, len(_PRODUCTS), size=n_base)
    region_idx = rng.integers(0, len(_REGIONS), size=n_base)
    products = list(_PRODUCTS)

    start = pd.Timestamp("2024-01-01")
    day_offsets = rng.integers(0, 366, size=n_base)
    dates = [(start + pd.Timedelta(days=int(d))).strftime("%Y-%m-%d") for d in day_offsets]

    units = rng.integers(1, 40, size=n_base).astype(int)
    unit_price = np.round(_BASE_PRICES[product_idx] * rng.uniform(0.85, 1.15, size=n_base), 2)
    revenue = np.round(units * unit_price, 2)

    frame = pd.DataFrame(
        {
            "order_id": np.arange(1001, 1001 + n_base, dtype=int),
            "date": dates,
            "region": [_REGIONS[i] for i in region_idx],
            "product": [products[i] for i in product_idx],
            "category": [_PRODUCTS[products[i]] for i in product_idx],
            "units": units,
            "unit_price": unit_price,
            "revenue": revenue,
        }
    )
    return _inject_dirt(frame, rng)


def write_demo_csv(path: str | Path, seed: int = 42) -> Path:
    """Write the demo frame as CSV (creating parent dirs) and return the path."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    generate_demo_frame(seed).to_csv(target, index=False)
    return target
