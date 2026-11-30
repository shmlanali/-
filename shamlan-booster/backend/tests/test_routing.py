import pytest

from app.routing import choose_stable_route, route_score


def test_loss_is_penalized_more_than_equal_latency_increase():
    clean = route_score(50, 2, 0)
    lossy = route_score(50, 2, 2)
    assert lossy > clean


def test_invalid_measurements_are_rejected():
    with pytest.raises(ValueError):
        route_score(20, 1, 101)


def test_route_hysteresis_keeps_current_for_small_gain():
    routes = [
        {"node_id": "current", "score": 100.0},
        {"node_id": "new", "score": 96.0},
    ]
    assert choose_stable_route(routes, "current")["node_id"] == "current"


def test_route_hysteresis_switches_for_material_gain():
    routes = [
        {"node_id": "current", "score": 120.0},
        {"node_id": "new", "score": 90.0},
    ]
    assert choose_stable_route(routes, "current")["node_id"] == "new"
