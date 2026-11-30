from app.multipath import recommend_multipath


def test_multipath_requires_independent_paths():
    result = recommend_multipath([
        {"node_id": "a", "rtt_ms": 35, "jitter_ms": 3, "packet_loss_pct": 0.1, "independent": False},
        {"node_id": "b", "rtt_ms": 42, "jitter_ms": 4, "packet_loss_pct": 0.2, "independent": False},
    ])
    assert result["mode"] == "single"
    assert [item["node_id"] for item in result["selected"]] == ["a"]


def test_multipath_selects_two_healthy_independent_paths():
    result = recommend_multipath([
        {"node_id": "a", "rtt_ms": 35, "jitter_ms": 3, "packet_loss_pct": 0.1, "independent": False},
        {"node_id": "b", "rtt_ms": 42, "jitter_ms": 4, "packet_loss_pct": 0.2, "independent": True},
        {"node_id": "c", "rtt_ms": 120, "jitter_ms": 20, "packet_loss_pct": 1.0, "independent": True},
    ])
    assert result["mode"] == "multipath_candidate"
    assert [item["node_id"] for item in result["selected"]] == ["a", "b"]


def test_multipath_rejects_unhealthy_paths():
    result = recommend_multipath([
        {"node_id": "a", "rtt_ms": 35, "jitter_ms": 3, "packet_loss_pct": 8, "independent": False},
    ])
    assert result["mode"] == "unavailable"
