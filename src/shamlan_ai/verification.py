"""Conservative knowledge review helpers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Review:
    useful: bool
    evidence_sufficient: bool
    confidence: float
    reasons: list[str]


def assess_claim(
    claim: str,
    sources: list[str],
    *,
    independent_sources: int = 0,
    directly_tested: bool = False,
    contains_contradiction: bool = False,
) -> Review:
    """Score evidence quality; this is triage, not a proof-of-truth engine."""
    reasons: list[str] = []
    useful = bool(claim.strip())
    if not useful:
        reasons.append("Claim is empty.")
    if not sources:
        reasons.append("No sources were supplied.")
    if contains_contradiction:
        reasons.append("Conflicting evidence needs resolution.")
    if directly_tested:
        confidence = 0.85
        reasons.append("A direct test was reported; inspect its method and reproducibility.")
    else:
        confidence = min(0.75, 0.25 + 0.15 * max(0, independent_sources))
    if not sources:
        confidence = min(confidence, 0.2)
    if contains_contradiction:
        confidence = min(confidence, 0.35)
    sufficient = bool(sources) and (independent_sources >= 2 or directly_tested) and not contains_contradiction
    if not sufficient:
        reasons.append("Keep as an unverified candidate; do not promote automatically.")
    return Review(useful, sufficient, confidence, reasons)
