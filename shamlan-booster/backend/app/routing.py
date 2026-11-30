"""Deterministic route scoring and anti-flapping selection.

Scores are comparable only for measurements taken from the same client,
destination profile and measurement window. Lower scores are better.
"""
from __future__ import annotations


def route_score(rtt_ms: float, jitter_ms: float, packet_loss_pct: float) -> float:
    """Penalize latency, variation and loss; loss receives an extra nonlinear cost."""
    if min(rtt_ms, jitter_ms, packet_loss_pct) < 0 or packet_loss_pct > 100:
        raise ValueError("invalid network measurement")
    return rtt_ms + 1.8 * jitter_ms + 12.0 * packet_loss_pct + 0.08 * packet_loss_pct**2


def choose_stable_route(candidates: list[dict], current_node_id: str | None,
                        min_improvement_pct: float = 8.0) -> dict:
    """Avoid switching routes for tiny score differences (route flapping)."""
    if not candidates:
        raise ValueError("at least one route candidate is required")
    best = min(candidates, key=lambda item: item["score"])
    current = next((item for item in candidates if item["node_id"] == current_node_id), None)
    if current is None or best["node_id"] == current["node_id"]:
        return best
    improvement_pct = ((current["score"] - best["score"]) / max(current["score"], 1.0)) * 100
    return best if improvement_pct >= min_improvement_pct else current
