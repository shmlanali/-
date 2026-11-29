"""External models are read-only advisors, not trusted memory writers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class Advice:
    advisor: str
    answer: str
    sources: list[str]


class Advisor(Protocol):
    name: str

    def consult(self, question: str) -> Advice:
        """Return advice only. Implementations must not mutate memory or run tools."""
        ...


class ManualAdvisor:
    """A zero-dependency placeholder for pasting responses from free model websites."""

    name = "manual"

    def consult(self, question: str) -> Advice:
        raise RuntimeError(
            "No advisor is configured. Ask a model separately, then submit its answer "
            "for review; never paste private secrets into external services."
        )
