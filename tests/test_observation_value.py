from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient

from polaris.api import app
from polaris.observation_value import (
    binary_likelihood,
    choose_request,
    exact_evsi,
    sample_signal,
    usable_product,
)


def test_exact_evsi_perfect_erased_deterministic_and_uninformative():
    loss = np.array([[0.0, 2.0], [2.0, 0.0]])
    ideal = exact_evsi(loss, binary_likelihood([0, 1], 1.0, 0.0))
    assert ideal["gross"] == 1.0
    assert ideal["actions"] == [0, 1, None]
    assert ideal["posterior_effective_members"] == [1.0, 1.0, None]
    assert exact_evsi(loss, binary_likelihood([0, 1], 0.5, 0.4))["gross"] == pytest.approx(0.0)
    assert exact_evsi(loss, binary_likelihood([1, 1], 1.0, 0.0))["gross"] == 0.0
    assert exact_evsi(loss, binary_likelihood([0, 1], 1.0, 0.25))["gross"] == pytest.approx(0.75)
    assert (
        exact_evsi(np.array([[1.0, 1.0], [2.0, 2.0]]), binary_likelihood([0, 1], 1.0, 0.0))["gross"]
        == 0.0
    )
    with pytest.raises(ValueError, match="probabilities"):
        exact_evsi(loss, np.ones((2, 2)))


def test_delay_and_budget_can_both_block_acquisition():
    scores = {"O1": {"net": -0.04, "net_without_delay": 0.12, "cost": 0.2}}
    assert choose_request(scores, "V5", 0.25, 0, 0) is None
    assert choose_request(scores, "V4", 0.25, 0, 0) == "O1"
    assert choose_request(scores, "V4", 0.15, 0, 0) is None


def test_product_has_verified_time_lineage_and_coordinates():
    now = datetime(2024, 1, 1, tzinfo=UTC)
    issue = now - timedelta(hours=2)
    product = {
        "source": "synthetic-direct",
        "observed": issue.isoformat(),
        "released": now.isoformat(),
        "position": [-2500000, 1200000],
        "sic": [[0.5, np.nan]],
    }
    args = (["sic", "iceberg"], issue, now, (1, 2))
    assert usable_product(product, *args)
    for k, bad in (
        ("position", [np.inf, 0]),
        ("source", "unknown"),
        ("observed", "bad"),
        ("released", (now + timedelta(seconds=1)).isoformat()),
        ("sic", [[-0.1, 0.2]]),
    ):
        assert not usable_product(dict(product, **{k: bad}), *args)
    assert sample_signal((0, 1), 1.0, 0.0, np.random.default_rng(59)) == (0, 1)
    assert sample_signal((0, 1), 1.0, 1.0, np.random.default_rng(59)) is None


def test_replay_endpoint_identifies_synthetic_observation_experiment():
    client = TestClient(app)
    replay = client.get("/validation/observations/0-0/V5")
    assert replay.status_code == 200
    result = replay.json()
    assert result["provenance"] == "SYNTHETIC / CONTROLLED SIMULATION"
    assert "observation" in result["voyage"]
    assert client.get("/validation/observations/unknown/V5").status_code == 404
    assert client.get("/validation/observations/0-0/R4").status_code == 422


def test_acquisition_timeout_preserves_the_navigation_fallback(monkeypatch):
    from scripts.evaluate_observation_acquisition import Acquisition, world

    _, releases = world("stable", np.random.SeedSequence(11))
    release = releases[2]
    hour = release.available_hour
    now = release.graph.grid.scenario.issue_time

    def timeout(*args):
        raise TimeoutError

    def forbidden(*args):
        pytest.fail("Estimator timeout called the verifying observation service")

    observation = Acquisition("V5", "stable", forbidden, (0.15, 4.0), [])
    monkeypatch.setattr("scripts.evaluate_observation_acquisition.plan", timeout)
    assert observation(release, (2, 0), (2, 5), now, hour, None) is None
    assert observation.record["status"] == "estimator_timed_out"


def test_all_recorded_acquisition_holds_are_causal_and_use_one_budget():
    import json

    from scripts.evaluate_observation_acquisition import OUT

    report = json.loads((OUT / "results.json").read_text())
    for episode in report["episodes"]:
        for trip in episode["policies"].values():
            record = trip["observation"]
            if not record.get("request"):
                assert trip["loss_with_acquisition"] == trip["loss"]
                continue
            assert record["cost"] <= record["budget"]
            assert record["forecast_issue"] <= record["forecast_available"] <= record["observed_hour"]
            assert record["observed_hour"] < record["release_hour"] <= record["decision_hour"]
            holds = [e for e in trip["events"] if e["status"] == "awaiting_observation"]
            assert holds and all(e["position"] == e["next_position"] for e in holds)
            assert trip["loss_with_acquisition"] == pytest.approx(trip["loss"] + record["cost"])
