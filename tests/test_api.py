from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from polaris.api import app
from polaris.hazard import VESSELS, field
from polaris.scenarios import build

client = TestClient(app)


@pytest.fixture(scope="module")
def route_plan():
    result = client.post("/route/optimize", json={})
    assert result.status_code == 200, result.text
    return result.json()["routes"]


def test_schema_and_validation_errors():
    spec = client.get("/openapi.json").json()["paths"]
    for path in ("/environment", "/icebergs", "/route/{route_id}", "/model/{model_id}", "/quality",
                 "/forecast/sea-ice", "/forecast/iceberg", "/scenarios/build", "/hazard/build",
                 "/route/optimize", "/route/replan"):
        assert path in spec
    assert client.get("/environment?hour=73").status_code == 422
    assert client.get("/icebergs?hour=5").status_code == 422
    assert client.get("/quality?row=-1&column=2").status_code == 422
    assert client.post("/route/optimize", json={"start": [1, 1], "goal": [1, 1]}).status_code == 422
    assert client.get("/route/missing").status_code == 404
    assert client.get("/model/missing").status_code == 404


def test_forecast_joint_members_and_quality():
    sea = client.post("/forecast/sea-ice", json={"hour": 24, "include_members": True}).json()
    berg = client.post("/forecast/iceberg", json={"hour": 24}).json()
    ensemble = client.post("/scenarios/build", json={}).json()
    assert sea["meta"]["scenario_set_id"] == berg["meta"]["scenario_set_id"] == ensemble["scenario_set_id"]
    assert sea["meta"]["dataset_id"] == ensemble["dataset_id"]
    assert sea["meta"]["source_cutoff"] == ensemble["source_cutoff"] == ensemble["issue_time"]
    assert set(sea["members"]) == set(berg["tracks_m"]) == set(ensemble["member_ids"])
    assert sum(ensemble["member_weights"].values()) == pytest.approx(1)
    assert client.get("/quality?row=7&column=12&case=withheld").json()["status"] == "INSUFFICIENT_EVIDENCE"
    request = {"row": 7, "column": 12, "case": "withheld", "hour": 24}
    result = client.post("/hazard/build", json=request).json()
    assert result["event_frequency"] is result["severity_by_member"] is None
    assert result["evidence"]["status"] == "INSUFFICIENT_EVIDENCE"
    request["scenario_set_id"] = "incorrect"
    assert client.post("/hazard/build", json=request).status_code == 409


def test_environment_does_not_hide_valid_sic_when_joint_hazard_is_unavailable(monkeypatch):
    scenario = build()
    grid = field(replace(scenario, wind_m_s=np.full_like(scenario.wind_m_s, np.nan)), VESSELS["research"])
    monkeypatch.setattr("polaris.api.cached_field", lambda *_: grid)
    environment = client.get("/environment").json()
    cell = next(cell for cell in environment["cells"] if (cell["row"], cell["column"]) == (7, 2))
    assert cell["forecast_sic"] == pytest.approx(grid.mean_sic[0, 7, 2])
    assert cell["hazard_frequency"] is None
    assert cell["quality"] == "INSUFFICIENT_EVIDENCE"
    hazard = client.post("/hazard/build", json={"row": 7, "column": 2}).json()
    assert hazard["valid_member_count"] == 0 and hazard["total_member_count"] == len(scenario.member_ids)


def test_invalid_unmasked_observation_stays_unavailable_across_api_views(monkeypatch):
    initial = build()
    observed = initial.observed_sic.copy()
    observed[7, 2] = np.nan
    scenario = replace(initial, observed_sic=observed)
    grid = field(scenario, VESSELS["research"])
    monkeypatch.setattr("polaris.api.build", lambda *_, **__: scenario)
    monkeypatch.setattr("polaris.api.cached_field", lambda *_: grid)
    forecast = client.post("/forecast/sea-ice", json={}).json()
    assert forecast["mean"][7][2] is None
    cells = client.get("/environment").json()["cells"]
    cell = next(cell for cell in cells if (cell["row"], cell["column"]) == (7, 2))
    assert cell["observed_sic"] is cell["forecast_sic"] is cell["hazard_frequency"] is None
    assert cell["quality"] == "INSUFFICIENT_EVIDENCE"


def test_routes_repeat_and_replan_with_attribution(route_plan):
    assert len(route_plan) == 4
    again = client.post("/route/optimize", json={}).json()["routes"]
    assert route_plan == again
    route = route_plan["balanced"]
    assert route == client.get("/route/" + route["route_id"]).json()
    trace = client.post("/route/replan", json={"route_id": route["route_id"], "case": "withheld"}).json()
    assert trace["triggered"] and trace["switched"] and trace["decision"] == "switch"
    assert trace["old_route_id"] == route["route_id"] != trace["new_route_id"]
    assert not next(x for x in trace["counterfactuals"] if x["held_component"] == "evidence")["would_switch"]
    harmless = client.post("/route/replan", json={"route_id": route["route_id"], "case": "initial"}).json()
    assert not harmless["triggered"] and harmless["decision"] == "retain"
    assert client.post("/route/optimize", json={"departure_hour": 72}).status_code == 409


def test_route_timed_trace_matches_map_issue(route_plan):
    route = route_plan["safer"]
    trace = client.post("/route/replan", json={"route_id": route["route_id"], "case": "update"}).json()
    env = client.get("/environment?case=update").json()
    assert trace["decision"] == "switch"
    assert trace["scenario_event"] == env["meta"]["scenario_event"] == "iceberg_position_correction"
    assert trace["new_issue_time"] == env["meta"]["issue_time"]
    assert trace["route"]["scenario_set_id"] == env["meta"]["scenario_set_id"]
    assert any(x["held_component"] == "iceberg" and not x["would_switch"] for x in trace["counterfactuals"])


def test_model_provenance_and_research_scope(route_plan):
    historical = client.get("/model/historical-baselines").json()
    synthetic = client.get("/model/synthetic-ablations").json()
    assert historical["provenance"] == "archival-observation-date"
    assert synthetic["provenance"] == "synthetic-fixture"
    assert synthetic["report"]["variants"]["B3"]["quality_gate"]
    assert route_plan["balanced"]["provenance"] == "synthetic-fixture"
    assert "fuel_liters" not in route_plan["balanced"]
    assert "collision_probability" not in client.post("/hazard/build", json={"row": 7, "column": 12}).json()


def test_exploratory_voi_endpoint():
    response = client.post("/observations/value", json={})
    assert response.status_code == 200
    result = response.json()
    assert result["provenance"] == "experimental-synthetic-voi"
    assert {c["id"] for c in result["candidates"]} == {"berg-northing", "sic-central", "sic-south"}
    assert all(c["gross_voi"] >= 0 for c in result["candidates"])
    assert all(c["feasible"] and not c["recommended"] for c in result["candidates"])


def test_absolute_departure_is_stable_across_issue_updates(route_plan):
    original = route_plan["safer"]
    absolute = "2024-09-15T21:30:00+05:30"
    for case, lead in (("initial", 4), ("update", 2)):
        response = client.post("/route/optimize", json={"case": case, "departure_time": absolute})
        assert response.status_code == 200, response.text
        selected = response.json()["routes"]["safer"]
        assert selected["departs_at"] == original["departs_at"]
        assert selected["forecast_issue_time"] == client.get(f"/environment?case={case}").json()["meta"]["issue_time"]
        assert selected["path"][0]["valid_time"] == selected["departs_at"]
        assert selected["path"][0]["arrival_hours"] == lead
    replay = client.post("/route/replan", json={"route_id": original["route_id"], "case": "update"}).json()
    assert replay["route"]["departs_at"] == original["departs_at"]
    assert replay["route"]["path"][0]["arrival_hours"] == 2


@pytest.mark.parametrize("body", [
    {"departure_time": "2024-09-15T16:00:00"},
    {"departure_time": "2024-09-15T16:01:00Z"},
    {"departure_time": "2024-09-15T16:00:00.000001Z"},
    {"departure_time": 1726416000},
    {"departure_time": "2024-09-18T16:00:00Z"},
    {"case": "update", "departure_time": "2024-09-15T12:00:00Z"},
    {"departure_time": "2024-09-15T16:00:00Z", "departure_hour": 4},
])
def test_invalid_departure_contract_is_rejected(body):
    assert client.post("/route/optimize", json=body).status_code == 422
    assert client.post("/observations/value", json=body).status_code == 422
