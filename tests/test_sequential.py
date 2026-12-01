import numpy as np
import pytest
from fastapi.testclient import TestClient

from polaris.api import app
from polaris.routing import Q, cvar
from polaris.routing_validation import reference_cvar
from polaris.sequential import Release, latest, operational_loss, voyage
from scripts.evaluate_sequential import CFG, world


def test_release_time_prevents_future_cycles_from_leaking():
    first, delayed, outage = Release(0, 0, None), Release(4, 10, None), Release(12, 12, None)
    assert latest((first, delayed, outage), 8) == first
    assert latest((first, delayed, outage), 10) == delayed
    assert latest((first, delayed, outage), 12) == outage


@pytest.mark.parametrize("family", ["stable", "missing_sic", "outage", "physical_barrier"])
def test_waypoint_continuity_and_determinism(family):
    def run():
        truth, releases = world(family, np.random.SeedSequence(99992))
        return voyage("R4", releases, truth, CFG, 0.035, {})

    trip = run()
    assert trip == run()
    position, hour = tuple(CFG["start"]), 0
    for event in trip["events"]:
        assert (event["position"], event["hour"]) == (position, hour)
        assert event["forecast_issue"] <= event["forecast_available"] <= hour < event["end_hour"]
        new = event["next_position"]
        assert max(abs(a - b) for a, b in zip(position, new, strict=True)) <= 1
        assert event.get("speed_kmh", 0) <= event["vessel_top_speed_kmh"]
        position, hour = new, event["end_hour"]
    assert trip["completed"] == (position == tuple(CFG["goal"]))
    assert trip["elapsed_hours"] <= CFG["deadline_hours"]


def test_cost_and_independent_tail():
    trip = dict(exposure=4, waiting_hours=2, switches=1, violations=1, completed=False, remaining_km=20)
    assert operational_loss(trip, CFG, 0.15) == pytest.approx(11.61)
    losses = np.arange(12)
    assert cvar(losses, Q) == pytest.approx(reference_cvar(losses, Q))


def test_sequential_replay_is_explicitly_synthetic():
    client = TestClient(app)
    response = client.get("/validation/sequential/0-0/R4")
    assert response.status_code == 200
    assert response.json()["provenance"] == "SYNTHETIC / CONTROLLED SIMULATION"
    assert response.json()["voyage"]["events"]
    assert client.get("/validation/sequential/unknown/R4").status_code == 404
    assert client.get("/validation/sequential/0-0/R5").status_code == 422


def test_voyage_waits_when_the_initial_forecast_is_late():
    from dataclasses import replace

    truth, releases = world("stable", np.random.SeedSequence(99992))
    first = replace(releases[0], available_hour=2)
    trip = voyage("R0", (first, *releases[1:]), truth, CFG, 0.035, {})
    missed, accepted = trip["events"][:2]
    assert missed["status"] == "forecast_unavailable"
    assert missed["forecast_issue"] is None
    assert missed["position"] == missed["next_position"] == tuple(CFG["start"])
    assert accepted["hour"] == 2 and accepted["status"] == "route_accepted"


def test_search_timeout_holds_at_current_waypoint(monkeypatch):
    truth, releases = world("stable", np.random.SeedSequence(99992))

    def timeout(*args):
        raise TimeoutError

    monkeypatch.setattr("polaris.sequential.route_candidates", timeout)
    trip = voyage("R4", releases, truth, CFG, 0.035, {})
    assert not trip["completed"]
    assert trip["distance_km"] == 0
    assert all(e["status"] == "replanning_timed_out" for e in trip["events"])
