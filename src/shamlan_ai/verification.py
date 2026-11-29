"""Evidence triage; a model answer alone never verifies a claim."""
from __future__ import annotations
from dataclasses import dataclass

@dataclass
class Review:
    useful: bool
    evidence_sufficient: bool
    confidence: float
    reasons: list[str]
    status: str = "candidate"


def assess_claim(claim: str, sources: list[str], *, independent_sources: int = 0,
                 directly_tested: bool = False, contains_contradiction: bool = False,
                 evidence_for: list[str] | None = None,
                 evidence_against: list[str] | None = None) -> Review:
    reasons: list[str] = []
    useful = bool(claim.strip())
    if not useful: reasons.append("Claim is empty.")
    if not sources: reasons.append("No traceable sources supplied.")
    if contains_contradiction or evidence_against:
        reasons.append("Contradictory or adverse evidence requires resolution.")
    confidence = min(0.75, 0.25 + 0.15 * max(0, independent_sources))
    if directly_tested:
        confidence = max(confidence, 0.85)
        reasons.append("A direct test was reported; method and reproducibility still require review.")
    if not sources: confidence = min(confidence, 0.2)
    if contains_contradiction or evidence_against: confidence = min(confidence, 0.35)
    sufficient = bool(claim.strip() and sources and (independent_sources >= 2 or directly_tested)
                      and not contains_contradiction and not evidence_against)
    status = "verified" if sufficient else ("conflicted" if contains_contradiction or evidence_against else "candidate")
    if not sufficient: reasons.append("Not eligible for automatic promotion; owner review remains required.")
    return Review(useful, sufficient, confidence, reasons, status)
