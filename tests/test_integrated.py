import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from polaris import api
from polaris.sequential import Release
from scripts.evaluate_integrated import NAV, OUT, audit, paired


def test_paired_uses_complete_strata():
    result = paired([1, 1, -2, -2], 2)
    assert result["ci95"] == [-0.5, -0.5]
    assert (result["better"], result["worse"]) == (2, 2)


@pytest.mark.parametrize(
    "overrides", [{"forecast_available": 2}, {"next_position": [0, 5]}, {"hour": -2}, {"end_hour": 0}]
)
def test_replay_rejects_invalid_transition(overrides):
    event = dict(
        utc="2026-01-01T00:00:00+00:00",
        position=NAV["start"],
        hour=0,
        end_hour=2,
        next_position=NAV["start"],
        forecast_issue=0,
        forecast_available=0,
    )
    with pytest.raises(ValueError):
        audit(dict(events=[event | overrides], completed=False, elapsed_hours=2), [Release(0, 0, None)])


def test_integrated_endpoint_and_common_worlds():
    client = TestClient(api.app)
    a = client.get("/validation/integrated/0/S0").json()
    b = client.get("/validation/integrated/0/S5").json()
    assert a["seed"] == b["seed"]
    assert a["voyage"]["events"][0]["position"] == b["voyage"]["events"][0]["position"]
    assert client.get("/validation/integrated/-1/S5").status_code == 422
    assert client.get("/validation/integrated/999/S5").status_code == 404
    assert client.get("/validation/integrated/0/R4").status_code == 422
    with pytest.raises(ValueError):
        paired(np.ones(5), 2)


def test_ledger_corruption_is_explicit(monkeypatch, tmp_path):
    folder = tmp_path / "data/evaluation/scientific_validation/integrated"
    folder.mkdir(parents=True)
    (folder / "summary.json").write_text((OUT / "summary.json").read_text())
    (folder / "voyages.json.gz").write_bytes(b"damaged")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    api.integrated_voyages.cache_clear()
    assert TestClient(api.app).get("/validation/integrated/0/S2").status_code == 503


def test_original_historical_evidence_gate():
    counts = json.loads((OUT.parent / "environmental_matching/counts.json").read_text())
    assert counts["pairs"] == 96
    assert counts["strict"] == counts["exact_retrospective"] == 0


def test_matched_representation_preserves_forcing_trajectories():
    from scripts.evaluate_c1_controlled import same_marginals
    from scripts.evaluate_integrated import represent
    from scripts.evaluate_sequential import world

    _, releases = world("stable", np.random.SeedSequence(832017))
    alternate = represent(releases, "independent", np.arange(NAV["members"])[::-1], False)
    for a, b in zip(releases, alternate, strict=True):
        assert a.issued_hour == b.issued_hour and a.available_hour == b.available_hour
        assert same_marginals(a.graph.grid.scenario, b.graph.grid.scenario)
        assert a.graph.grid.vessel == b.graph.grid.vessel


def test_observation_cost_and_wait_are_charged_on_actual_voyage():
    eligible = next(
        row for row in api.integrated_voyages() if row["systems"]["S5"]["observation"].get("request")
    )
    t = eligible["systems"]["S5"]
    obs = t["observation"]
    delta = t["total"] - t["loss"] - 0.002 * t["distance_km"] - 0.01 * t["elapsed_hours"]
    assert delta == pytest.approx(obs["cost"])
    for e in t["events"]:
        if obs["observed_hour"] <= e["hour"] < obs["release_hour"]:
            assert e["position"] == e["next_position"]
            assert e["status"] == "awaiting_observation"
