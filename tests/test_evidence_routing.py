import json
from dataclasses import replace
from datetime import timedelta

import numpy as np
import pytest

from polaris.data import ROOT, config
from polaris.evidence_ablation import admissible_schedule, observation_cases
from polaris.hazard import VESSELS, field, query
from polaris.quality import Quality, freshness_reason
from polaris.routing import RouteGraph, optimize
from polaris.routing_validation import (
    exact_case,
    exact_fixture,
    replan_checks,
    routing_report,
    sic_fixture,
    timed_loss_check,
)
from polaris.scenarios import ISSUE, LEADS, build


@pytest.mark.parametrize("invalid", [np.nan, np.inf, -.01, 1.01])
def test_invalid_sic_observation_cannot_be_reported_as_observed(invalid):
    scenario = build(members=8)
    observed = scenario.observed_sic.copy()
    observed[7, 2] = invalid
    grid = field(replace(scenario, observed_sic=observed), VESSELS["research"])
    result = query(grid, 7, 2, 0)
    assert grid.complete[0, 7, 2]
    assert result["evidence"]["status"] == "INSUFFICIENT_EVIDENCE"
    assert "SIC_MISSING" in result["evidence"]["reason_codes"]
    assert result["event_frequency"] is None
    assert result["evidence"]["last_observed_at"] is None
    assert not RouteGraph(grid).valid((7, 2), 0)
    assert RouteGraph(grid, strict=False).valid((7, 2), 0)


def test_evidence_ineligible_origin_cannot_publish_zero_route_exposure():
    grid = field(build("withheld", members=8), VESSELS["research"])
    origin = ((7, 10),)
    assert RouteGraph(grid).replay(origin, ISSUE) is None
    route = RouteGraph(grid, strict=False).replay(origin, ISSUE)
    assert route is not None
    assert "SIC_MISSING" in route.warnings
    assert route.public(grid, "balanced")["expected_exposure"] is None


@pytest.mark.parametrize(("source", "review", "exclude"), [("sic", 24, 120), ("iceberg", 48, 96)])
def test_freshness_threshold_edges_and_invalid_times(source, review, exclude):
    label = source.upper()
    assert freshness_reason(source, review) is None
    assert freshness_reason(source, review + .01) == f"STALE_{label}"
    assert freshness_reason(source, exclude) == f"STALE_{label}"
    assert freshness_reason(source, exclude + .01) == f"{label}_OBSERVATION_TOO_OLD"
    for missing in (-.01, np.inf, np.nan, None):
        assert freshness_reason(source, missing) == f"{label}_OBSERVATION_UNAVAILABLE"


def test_matched_evidence_cases_preserve_physical_severity_and_hide_unsupported_route_metrics():
    initial = build(members=8)
    cases = observation_cases(initial)
    vessel = VESSELS["research"]
    previous = field(initial, vessel)
    cells = ((7, 10), (7, 11), (7, 12))
    original = RouteGraph(previous).replay(cells, ISSUE)
    assert original is not None
    for name, status, reason, eligible in (
        ("sic_review_age", Quality.LOW, "STALE_SIC", True),
        ("severe_sic_age", Quality.INSUFFICIENT, "SIC_OBSERVATION_TOO_OLD", False),
        ("observation_barrier", Quality.INSUFFICIENT, "SIC_MISSING", False),
    ):
        grid = field(cases[name], vessel)
        np.testing.assert_array_equal(grid.severity, previous.severity)
        np.testing.assert_array_equal(grid.frequency, previous.frequency)
        evidence = grid.evidence(7, 12, 0)
        assert evidence["status"] == status and reason in evidence["reason_codes"]
        route = RouteGraph(grid, strict=False).replay(cells, ISSUE)
        assert route is not None and route.path == original.path
        assert admissible_schedule(route, RouteGraph(grid)) is eligible
        assert (route.public(grid, "balanced")["tail_exposure"] is not None) is eligible


def test_timed_missing_arrival_blocks_both_policies_but_fresh_sic_zero_is_valid():
    sic = np.zeros((8, len(LEADS), 1, 2))
    sic[:3, 2, 0, 1] = np.nan
    scenario = sic_fixture(sic, 50, "missing-at-arrival")
    grid = field(scenario, VESSELS["research"])
    assert query(grid, 0, 1, 0)["event_frequency"] == 0.
    assert query(grid, 0, 1, 2)["event_frequency"] is None
    for strict in (True, False):
        graph = RouteGraph(grid, strict=strict)
        assert graph.valid((0, 1), 0)
        assert not graph.timed_edge_is_feasible((0, 0, 0), (0, 1, 2))
        assert graph.replay(((0, 0), (0, 1)), ISSUE) is None


def test_sic_limit_routes_differ_by_vessel_even_with_good_evidence():
    sic = np.zeros((8, len(LEADS), 1, 2))
    sic[:5, :, 0, 1] = VESSELS["research"].ice_limit
    scenario = sic_fixture(sic, 10, "vessel-sic-limit")
    route = ((0, 0), (0, 1))
    for strict in (True, False):
        assert RouteGraph(field(scenario, VESSELS["research"]), strict=strict).replay(route, ISSUE) is None
        assert RouteGraph(field(scenario, VESSELS["ice-capable"]), strict=strict).replay(route, ISSUE)


def test_iceberg_clearance_is_vessel_specific_between_forecast_positions():
    scenario = sic_fixture(np.zeros((8, len(LEADS), 1, 2)), 50, "vessel-iceberg-clearance")
    berg = np.broadcast_to([25_000., 23_000.], scenario.iceberg_m.shape)
    scenario = replace(scenario, assess_icebergs=True, iceberg_m=berg)
    research = RouteGraph(field(scenario, VESSELS["research"]))
    capable = RouteGraph(field(scenario, VESSELS["ice-capable"]))
    assert research.valid((0, 0), 0) and research.valid((0, 1), 2)
    assert research.edge((0, 0, 0), (0, 1)) is None
    assert capable.edge((0, 0, 0), (0, 1))


def test_forecast_update_resamples_the_original_absolute_arrival():
    sic = np.zeros((8, len(LEADS), 1, 2))
    sic[:, 4, 0, 1] = .4
    vessel = VESSELS["research"]
    initial = sic_fixture(sic, 50, "timed-sic")
    shifted = np.concatenate([sic[:, 1:], sic[:, -1:]], axis=1)
    updated = replace(initial, issue_time=ISSUE + timedelta(hours=2), sic=shifted)
    departure = ISSUE + timedelta(hours=4)
    cells = ((0, 0), (0, 1))
    first = RouteGraph(field(initial, vessel)).replay(cells, departure)
    second = RouteGraph(field(updated, vessel)).replay(cells, departure)
    assert first is not None and second is not None
    assert first.depart == second.depart == departure
    assert first.path[-1] == (0, 1, 4)
    assert second.path[-1] == (0, 1, 3)
    assert first.eta == second.eta == 4.
    np.testing.assert_allclose(first.loss, (.4 / vessel.ice_limit)**2)
    np.testing.assert_array_equal(first.loss, second.loss)


def test_analytic_time_integration_and_fractional_cvar_by_joint_member():
    result = timed_loss_check()
    assert result["path"] == ((0, 0, 0), (0, 1, 2), (0, 2, 4))
    np.testing.assert_allclose(result["computed_member_losses"], result["expected_member_losses"])
    assert result["computed_cvar_90"] == pytest.approx(result["expected_cvar_90"])
    assert result["computed_cvar_70"] == pytest.approx(result["expected_cvar_70"])
    assert result["computed_cvar_90"] < result["sum_of_edge_cvar_90"]


def test_hysteresis_retains_when_below_margin_and_threshold_only_switches():
    result = replan_checks()
    hysteresis = result["policies"]["hysteresis"]
    threshold = result["policies"]["threshold-only"]
    assert 0 < result["objective_gain"] < hysteresis["switch_margin"]
    assert hysteresis["decision"] == "retain"
    assert threshold["decision"] == "switch"
    assert hysteresis["triggers"] == threshold["triggers"] == ["EVIDENCE_DETERIORATED"]
    assert hysteresis["departure_time"] == threshold["departure_time"] == result["depart_at"]
    assert result["original_path"][0][2] - result["replayed_path"][0][2] == 1


def test_archived_exact_reference_improves_without_regressing_any_objective():
    result = routing_report(config("evidence_routing")["exact_fixtures"])
    assert result["summary"]["feasibility_disagreements"] == 0
    assert result["summary"]["max_independent_score_error"] < 1e-12
    baseline = json.loads((ROOT / "data/evaluation/phase5/routing_validation.json").read_text())
    assert baseline["summary"]["positive_gaps"] == 5
    assert result["summary"]["positive_gaps"] <= 2
    assert result["summary"]["max_relative_gap"] <= .1744
    for new, old in zip(result["exact_cases"], baseline["exact_cases"], strict=True):
        assert new["fixture"] == old["fixture"]
        assert new["feasible_terminal_paths"] == old["feasible_terminal_paths"]
        for mode, scores in new["objectives"].items():
            if scores["exact_found"]:
                previous = old["objectives"][mode]
                assert scores["exact_score"] == pytest.approx(previous["exact_score"], abs=1e-12, rel=0)
                assert scores["approximate_score"] <= previous["approximate_score"] + 1e-12
    assert any(case["feasible_terminal_paths"] == 0 for case in result["exact_cases"])
    for case in result["exact_cases"]:
        for scores in case["objectives"].values():
            if scores["exact_found"]:
                assert scores["absolute_gap"] >= 0
                if scores["absolute_gap"] > 1e-12:
                    assert not scores["exact_path_in_candidate_set"]


@pytest.mark.parametrize("spec", config("route_optimization")["additional_exact_fixtures"], ids=lambda s: s["id"])
def test_fractional_tail_and_multibin_routes_match_independent_rescoring(spec):
    case = exact_case(spec)
    assert case["feasible_terminal_paths"] > 0
    grid = exact_fixture(spec)
    graph = RouteGraph(grid)
    routes = optimize(grid, case["start"], case["goal"], ISSUE)
    for mode, scores in case["objectives"].items():
        assert scores["exact_found"] and scores["approximate_found"]
        assert scores["approximate_score"] == pytest.approx(scores["exact_score"], abs=1e-12, rel=0)
        assert scores["independent_score_error"] < 1e-12
        route = routes[mode]
        assert all(state[:2] != case["goal"] for state in route.path[:-1])
        replay = graph.replay(tuple(state[:2] for state in route.path), ISSUE)
        assert replay is not None and route.path == replay.path
        np.testing.assert_array_equal(route.loss, replay.loss)
        if spec["id"] == "multibin-front":
            assert any(b[2] - a[2] > 1 for a, b in zip(route.path, route.path[1:]))


def test_refinement_rechecks_suffix_at_later_arrival():
    # The straight route reaches the last cell at bin 3. A diagonal detour
    # bypasses ice but shifts that same endpoint into a missing-data period.
    sic = np.zeros((8, len(LEADS), 2, 4))
    sic[:, :, 1, 1] = .46
    sic[:, 4:, 1, 3] = np.nan
    grid = field(sic_fixture(sic, 38, "late-gap"), VESSELS["research"])
    graph = RouteGraph(grid)
    straight = ((1, 0), (1, 1), (1, 2), (1, 3))
    detour = ((1, 0), (0, 1), (1, 2), (1, 3))
    assert graph.replay(detour[:-1], ISSUE) is not None
    assert graph.replay(detour, ISSUE) is None
    routes = optimize(grid, straight[0], straight[-1], ISSUE)
    assert len(routes) == 4
    for route in routes.values():
        assert route.path == tuple((*cell, i) for i, cell in enumerate(straight))
