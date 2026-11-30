"""Conservative multipath path selection (control-plane only).

This module recommends candidate paths from real client-side measurements.
It does not create tunnels, bond bandwidth, or forward packets.
"""
from __future__ import annotations


def recommend_multipath(candidates: list[dict], max_paths: int = 3) -> dict:
    if not 1 <= max_paths <= 4:
        raise ValueError("max_paths must be between 1 and 4")
    healthy = [
        item for item in candidates
        if item["rtt_ms"] <= 1000
        and item["jitter_ms"] <= 250
        and item["packet_loss_pct"] <= 5
    ]
    ranked = sorted(
        healthy,
        key=lambda item: (
            item["rtt_ms"]
            + 1.8 * item["jitter_ms"]
            + 12 * item["packet_loss_pct"]
            + 0.08 * item["packet_loss_pct"] ** 2
        ),
    )
    if not ranked:
        return {"mode": "unavailable", "selected": [], "reason": "No path passed health limits."}

    primary = ranked[0]
    selected = [primary]
    # Only consider additional paths explicitly marked as independently routed.
    for candidate in ranked[1:]:
        if len(selected) >= max_paths:
            break
        if not candidate.get("independent", False):
            continue
        if candidate["packet_loss_pct"] > 2:
            continue
        if candidate["rtt_ms"] > primary["rtt_ms"] + 50:
            continue
        selected.append(candidate)

    if len(selected) == 1:
        return {
            "mode": "single",
            "selected": selected,
            "reason": "No second independently routed path met conservative quality limits.",
        }
    return {
        "mode": "multipath_candidate",
        "selected": selected,
        "reason": "Multiple measured independent paths passed conservative limits; packet bonding is not enabled by this recommendation.",
    }
