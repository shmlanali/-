from __future__ import annotations

import json
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="SHAMLAN BOOSTER Control Plane",
    version="0.1.0",
    description="Early routing control API. It recommends routes from measured telemetry; it does not carry VPN traffic.",
)


class Node(BaseModel):
    id: str
    region: str
    endpoint: str
    protocol: str = "wireguard"
    enabled: bool = True


class Measurement(BaseModel):
    node_id: str
    rtt_ms: float = Field(ge=0, le=5000)
    jitter_ms: float = Field(ge=0, le=5000)
    packet_loss_pct: float = Field(ge=0, le=100)


class RouteRequest(BaseModel):
    game_id: str = Field(min_length=1, max_length=80)
    measurements: list[Measurement] = Field(min_length=1, max_length=200)


class RouteRecommendation(BaseModel):
    node_id: str
    region: str
    score: float
    rtt_ms: float
    jitter_ms: float
    packet_loss_pct: float


def load_nodes() -> list[Node]:
    raw = os.getenv("SHAMLAN_NODES_JSON", "[]")
    try:
        values = json.loads(raw)
        return [Node.model_validate(item) for item in values]
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise RuntimeError("SHAMLAN_NODES_JSON is invalid") from exc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "shamlan-booster-control-plane", "version": "0.1.0"}


@app.get("/v1/nodes", response_model=list[Node])
def get_nodes() -> list[Node]:
    return [node for node in load_nodes() if node.enabled]


@app.post("/v1/routes/recommend", response_model=RouteRecommendation)
def recommend_route(payload: RouteRequest) -> RouteRecommendation:
    nodes = {node.id: node for node in load_nodes() if node.enabled}
    candidates: list[RouteRecommendation] = []

    for measurement in payload.measurements:
        node = nodes.get(measurement.node_id)
        if node is None:
            continue
        # Lower is better. Loss is deliberately penalized heavily because
        # retransmission and real-time game traffic suffer from packet drops.
        score = (
            measurement.rtt_ms
            + 1.8 * measurement.jitter_ms
            + 12.0 * measurement.packet_loss_pct
        )
        candidates.append(
            RouteRecommendation(
                node_id=node.id,
                region=node.region,
                score=round(score, 3),
                rtt_ms=measurement.rtt_ms,
                jitter_ms=measurement.jitter_ms,
                packet_loss_pct=measurement.packet_loss_pct,
            )
        )

    if not candidates:
        raise HTTPException(
            status_code=422,
            detail="No measurements matched an enabled node. Configure SHAMLAN_NODES_JSON and submit node IDs.",
        )

    return min(candidates, key=lambda candidate: candidate.score)
