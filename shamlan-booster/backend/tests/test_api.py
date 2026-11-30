from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_nodes_empty_by_default(monkeypatch):
    monkeypatch.setenv("SHAMLAN_NODES_JSON", "[]")
    response = client.get("/v1/nodes")
    assert response.status_code == 200
    assert response.json() == []


def test_recommendation_uses_measured_quality(monkeypatch):
    monkeypatch.setenv(
        "SHAMLAN_NODES_JSON",
        '[{"id":"near","region":"test-a","endpoint":"192.0.2.1:51820"},'
        '{"id":"far","region":"test-b","endpoint":"192.0.2.2:51820"}]',
    )
    response = client.post(
        "/v1/routes/recommend",
        json={
            "game_id": "pubg-mobile",
            "measurements": [
                {"node_id": "near", "rtt_ms": 70, "jitter_ms": 8, "packet_loss_pct": 0.5},
                {"node_id": "far", "rtt_ms": 95, "jitter_ms": 2, "packet_loss_pct": 0},
            ],
        },
    )
    assert response.status_code == 200
    assert response.json()["node_id"] == "near"
