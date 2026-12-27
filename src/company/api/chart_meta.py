"""Frozen chart section taxonomy, humanized labels and section importance order."""

from __future__ import annotations

import re
from typing import Any

TREND_TOPICS = frozenset({"trend_primary", "trend_count", "growth_period"})
TOP_CONTRIBUTOR_TOPICS = frozenset({"group_primary", "group_avg_primary"})
MIX_TOPICS = frozenset({"group_secondary", "group_product"})
CATEGORY_TOPICS = frozenset({"category_counts", "composition"})
DISTRIBUTION_TOPICS = frozenset({"distribution"})
OUTLIER_TOPICS = frozenset({"box_primary_group", "box_primary", "box_secondary"})
RELATIONSHIP_TOPICS = frozenset({"correlation_heatmap", "scatter_pair", "scatter_pair_2"})
QUALITY_MISSING_TOPICS = frozenset({"quality_missing"})
QUALITY_SCHEMA_TOPICS = frozenset({"quality_distinct"})
QUALITY_CLEANING_TOPICS = frozenset({"quality_cleaning"})

SECTION_TREND = "Trend over time"
SECTION_TOP_CONTRIBUTORS = "Top contributors"
SECTION_CATEGORIES = "Categories"
SECTION_DISTRIBUTION = "Distribution"
SECTION_OUTLIERS = "Outliers"
SECTION_RELATIONSHIPS = "Relationships"
SECTION_OVERVIEW = "Overview"
SECTION_COMPLETENESS = "Completeness"
SECTION_SCHEMA = "Schema"
SECTION_CLEANING = "Cleaning"

# Importance order used to keep sections contiguous inside a dashboard.
SECTION_RANK: dict[str, int] = {
    SECTION_TREND: 0,
    SECTION_TOP_CONTRIBUTORS: 1,
    SECTION_CATEGORIES: 2,
    # "<Measure> mix" sections share this rank (handled in section_rank).
    SECTION_DISTRIBUTION: 4,
    SECTION_OUTLIERS: 5,
    SECTION_RELATIONSHIPS: 6,
    SECTION_OVERVIEW: 7,
    SECTION_COMPLETENESS: 8,
    SECTION_SCHEMA: 9,
    SECTION_CLEANING: 10,
}
_MIX_RANK = 3

_ACRONYM_WORDS = {
    "arr",
    "api",
    "arpu",
    "cac",
    "cpc",
    "cpm",
    "csat",
    "ctr",
    "id",
    "kpi",
    "ltv",
    "mrr",
    "nps",
    "roi",
    "sku",
    "sla",
    "url",
}


def humanize_label(value: Any) -> str:
    """Column name to plain words: underscores/dashes to spaces, acronyms upper."""
    text = re.sub(r"[_\-]+", " ", str(value or "")).strip()
    if not text:
        return ""
    return " ".join(
        word.upper() if word.lower() in _ACRONYM_WORDS else word for word in text.split()
    )


def title_label(value: Any) -> str:
    """Humanized label with its first word capitalized (acronyms keep their case)."""
    text = humanize_label(value)
    if not text:
        return ""
    first, _, rest = text.partition(" ")
    if not (len(first) > 1 and first.isupper()):
        first = first[:1].upper() + first[1:]
    return first + ((" " + rest) if rest else "")


def section_for_topic(topic: str, measure: str = "") -> str:
    """Frozen plain-language section heading for a chart topic."""
    if topic in TREND_TOPICS:
        return SECTION_TREND
    if topic in TOP_CONTRIBUTOR_TOPICS:
        return SECTION_TOP_CONTRIBUTORS
    if topic in MIX_TOPICS:
        head = title_label(measure)
        return f"{head} mix" if head else "Mix"
    if topic in CATEGORY_TOPICS:
        return SECTION_CATEGORIES
    if topic in DISTRIBUTION_TOPICS:
        return SECTION_DISTRIBUTION
    if topic in OUTLIER_TOPICS:
        return SECTION_OUTLIERS
    if topic in RELATIONSHIP_TOPICS:
        return SECTION_RELATIONSHIPS
    if topic in QUALITY_MISSING_TOPICS:
        return SECTION_COMPLETENESS
    if topic in QUALITY_SCHEMA_TOPICS:
        return SECTION_SCHEMA
    if topic in QUALITY_CLEANING_TOPICS:
        return SECTION_CLEANING
    return SECTION_OVERVIEW


def section_rank(section: str) -> int:
    if section in SECTION_RANK:
        return SECTION_RANK[section]
    if section == "Mix" or section.endswith(" mix"):
        return _MIX_RANK
    return SECTION_RANK[SECTION_OVERVIEW]
