from __future__ import annotations

import json
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.routing import choose_stable_route, route_score

app = FastAPI(
    title="SHAMLAN BOOSTER Control Plane",
    version="0.2.0",
    description="Routing control API. It scores measured telemetry; it does not carry VPN traffic.",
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
    current_node_id: str | None = Field(default=None, max_length=100)


class RouteRecommendation(BaseModel):
    node_id: str
    region: str
    score: float
    rtt_ms: float
    jitter_ms: float
    packet_loss_pct: float
    switched: bool


def load_nodes() -> list[Node]:
    raw = os.getenv("SHAMLAN_NODES_JSON", "[]")
    try:
        values = json.loads(raw)
        return [Node.model_validate(item) for item in values]
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise RuntimeError("SHAMLAN_NODES_JSON is invalid") from exc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "shamlan-booster-control-plane", "version": "0.2.0"}


@app.get("/v1/nodes", response_model=list[Node])
def get_nodes() -> list[Node]:
    return [node for node in load_nodes() if node.enabled]


@app.post("/v1/routes/recommend", response_model=RouteRecommendation)
def recommend_route(payload: RouteRequest) -> RouteRecommendation:
    nodes = {node.id: node for node in load_nodes() if node.enabled}
    candidates: list[dict] = []

    for measurement in payload.measurements:
        node = nodes.get(measurement.node_id)
        if node is None:
            continue
        candidates.append({
            "node_id": node.id,
            "region": node.region,
            "score": round(route_score(
                measurement.rtt_ms, measurement.jitter_ms, measurement.packet_loss_pct
            ), 3),
            "rtt_ms": measurement.rtt_ms,
            "jitter_ms": measurement.jitter_ms,
            "packet_loss_pct": measurement.packet_loss_pct,
        })

    if not candidates:
        raise HTTPException(
            status_code=422,
            detail="No measurements matched an enabled node. Configure SHAMLAN_NODES_JSON and submit node IDs.",
        )

    selected = choose_stable_route(candidates, payload.current_node_id)
    return RouteRecommendation(
        **selected,
        switched=payload.current_node_id is not None and selected["node_id"] != payload.current_node_id,
    )


class MultipathCandidate(BaseModel):
    node_id: str = Field(min_length=1, max_length=100)
    rtt_ms: float = Field(ge=0, le=5000)
    jitter_ms: float = Field(ge=0, le=5000)
    packet_loss_pct: float = Field(ge=0, le=100)
    independent: bool = False


class MultipathRequest(BaseModel):
    game_id: str = Field(min_length=1, max_length=80)
    candidates: list[MultipathCandidate] = Field(min_length=1, max_length=50)
    max_paths: int = Field(default=3, ge=1, le=4)


@app.post("/v1/routes/multipath/recommend")
def recommend_multipath_route(payload: MultipathRequest) -> dict:
    """Recommend measured relay paths; this endpoint does not bond or forward packets."""
    from app.multipath import recommend_multipath

    candidates = [item.model_dump() for item in payload.candidates]
    return recommend_multipath(candidates, payload.max_paths)
