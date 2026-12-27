"""Provider contract for the knowledge AI (stub now, local/cloud model later)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import pandas as pd

from company.analyze.analyzer import AnalysisResult


@dataclass
class AIContext:
    """Everything a provider may use to answer a question about one dataset."""

    dataset_name: str
    frame: pd.DataFrame
    analysis: AnalysisResult


@dataclass
class ProviderAnswer:
    """One provider answer with the data fields it was computed from."""

    text: str
    sources: list[str]
    grounded: bool


class AIProvider(Protocol):
    """Interface every knowledge-AI provider implements."""

    name: str

    def answer(self, question: str, context: AIContext) -> ProviderAnswer: ...
