from dataclasses import replace
from datetime import timedelta

import numpy as np
import pytest

from polaris.data import config
from polaris.decision import evaluate
from polaris.hazard import VESSELS, field, query
from polaris.route_benchmarks import exact_routing
from polaris.routing import RouteGraph, optimize
from polaris.scenarios import ISSUE, REGION, build
from polaris.voi import decision_control


def test_missing_sic_and_observed_open_water_are_distinct():
    scenario = build()
    sic = scenario.sic.copy()
    sic[:, 0, 7, 2] = np.nan
    sic[:, 0, 7, 3] = 0
    grid = field(replace(scenario, sic=sic), VESSELS["research"])
    missing = query(grid, 7, 2, 0)
    assert missing["event_frequency"] is None
    assert missing["severity_by_member"] is None
    assert "SIC_MISSING" in missing["evidence"]["reason_codes"]
    assert query(grid, 7, 3, 0)["event_frequency"] == 0
    assert np.isnan(grid.severity[:, 0, 7, 2]).all()
    assert not RouteGraph(grid).valid((7, 2), 0)
    assert not RouteGraph(grid, strict=False).valid((7, 2), 0)


def test_partial_members_are_filtered_at_points_and_blocked_for_routing():
    scenario = build(members=8)
    sic = scenario.sic.copy()
    sic[:, 0, 7, 2] = [np.nan, np.inf, .8, .2, .2, .2, .2, .2]
    sic[:3, 0, 7, 3] = np.nan
    grid = field(replace(scenario, sic=sic), VESSELS["research"])
    partial = query(grid, 7, 2, 0)
    assert partial["event_frequency"] == pytest.approx(1 / 6)
    assert set(partial["severity_by_member"]) == set(scenario.member_ids[2:])
    assert partial["evidence"]["missing_fraction"] == .25
    assert "PARTIAL_ENSEMBLE" in partial["evidence"]["reason_codes"]
    assert query(grid, 7, 3, 0)["event_frequency"] is None
    assert not RouteGraph(grid).valid((7, 2), 0)


def test_wind_and_current_contribute_without_iceberg_assessment():
    scenario = replace(build(), assess_icebergs=False)
    wind = np.zeros_like(scenario.wind_m_s)
    current = np.zeros_like(scenario.current_m_s)
    grid = field(replace(scenario, wind_m_s=wind, current_m_s=current), VESSELS["research"])
    wind[..., 0] = 10
    current[..., 0] = 2
    forced = field(replace(scenario, wind_m_s=wind, current_m_s=current), VESSELS["research"])
    assert forced.severity[0, 0, 7, 2] - grid.severity[0, 0, 7, 2] == pytest.approx(.27)
    assert not forced.blocked_berg.any()
    np.testing.assert_array_equal(grid.frequency, forced.frequency)


def test_missing_enabled_forcing_does_not_become_calm_weather():
    scenario = build()
    wind = scenario.wind_m_s.copy()
    wind[:, 0, 0] = np.nan
    grid = field(replace(scenario, wind_m_s=wind), VESSELS["research"])
    result = query(grid, 7, 2, 0)
    assert result["event_frequency"] is None
    assert "WIND_FORECAST_MISSING" in result["evidence"]["reason_codes"]
    assert not RouteGraph(grid).valid((7, 2), 0)


@pytest.mark.parametrize(("wind_enabled", "current_enabled", "severity"), [
    (True, False, .07), (False, True, .20), (False, False, 0.),
])
def test_disabled_forcing_is_excluded_and_enabled_components_keep_their_units(
    wind_enabled, current_enabled, severity,
):
    scenario = build(method="deterministic")
    wind = np.broadcast_to([10., 0.] if wind_enabled else [np.nan, np.nan], scenario.wind_m_s.shape)
    current = np.broadcast_to([2., 0.] if current_enabled else [np.nan, np.nan], scenario.current_m_s.shape)
    grid = field(replace(scenario, sic=np.zeros_like(scenario.sic), assess_icebergs=False,
                         wind_m_s=wind, current_m_s=current, assess_wind=wind_enabled,
                         assess_current=current_enabled), VESSELS["research"])
    assert grid.severity[0, 0, 7, 2] == pytest.approx(severity)
    assert query(grid, 7, 2, 0)["event_frequency"] == 0


def test_deterministic_id_tracks_requested_forcing_ensemble_size():
    smaller = build(method="deterministic", members=8)
    larger = build(method="deterministic", members=24)
    assert len(smaller.member_ids) == len(larger.member_ids) == 1
    assert smaller.id != larger.id


@pytest.mark.parametrize(("age", "status", "reason", "eligible"), [
    (10, "FORECAST_ASSESSED", None, True),
    (59, "LOW_CONFIDENCE", "STALE_ICEBERG", True),
    (120, "INSUFFICIENT_EVIDENCE", "ICEBERG_OBSERVATION_TOO_OLD", False),
    (None, "INSUFFICIENT_EVIDENCE", "ICEBERG_OBSERVATION_UNAVAILABLE", False),
])
def test_iceberg_freshness_changes_eligibility_without_changing_hazard(age, status, reason, eligible):
    scenario = build()
    vessel = VESSELS["research"]
    fresh = field(scenario, vessel)
    updated = field(replace(scenario, iceberg_age_h=age), vessel)
    result = query(updated, 7, 2, 2)
    assert result["evidence"]["status"] == status
    if reason:
        assert reason in result["evidence"]["reason_codes"]
    assert result["event_frequency"] == query(fresh, 7, 2, 2)["event_frequency"]
    np.testing.assert_array_equal(fresh.severity, updated.severity)
    assert RouteGraph(updated).valid((7, 2), 2) is eligible


def test_replan_reviews_stale_and_abstains_on_unsupported_evidence():
    scenario = build()
    previous = field(scenario, VESSELS["research"])
    route = optimize(previous, tuple(REGION["start"]), tuple(REGION["goal"]),
                     ISSUE + timedelta(hours=4))["balanced"]
    stale = field(build("stale"), previous.vessel)
    trace, retained = evaluate(route, previous, stale, "balanced")
    assert retained and trace["decision"] == "retain"
    assert "EVIDENCE_DETERIORATED" in trace["trigger_conditions"]
    assert trace["expected_delta"] == trace["tail_delta"] == 0
    unavailable = field(replace(scenario, iceberg_age_h=None), previous.vessel)
    trace, route = evaluate(route, previous, unavailable, "balanced")
    assert route is None and trace["decision"] == "abstain"


def test_synthetic_correction_is_separate_from_within_issue_drift():
    previous, corrected = build(), build("update")
    assert corrected.event == "iceberg_position_correction"
    assert corrected.issue_time - previous.issue_time == timedelta(hours=2)
    np.testing.assert_allclose(
        corrected.iceberg_m - previous.iceberg_m,
        np.broadcast_to([0., -100_000.], corrected.iceberg_m.shape),
    )
    for scenario in (previous, corrected):
        step_speed = np.linalg.norm(np.diff(scenario.iceberg_m, axis=1), axis=-1) / 7_200
        assert step_speed.max() < 1.25


def test_timed_edge_converges_after_two_slowdown_updates():
    scenario = build(method="deterministic")
    sic = np.full_like(scenario.sic, .92)
    sic[:, 2, 7, 3] = 0.
    sic[:, 3, 7, 3] = .61
    sic[:, 4:, 7, 3] = .96
    grid = field(replace(scenario, sic=sic, x_m=scenario.x_m * 3.2,
                         assess_icebergs=False, assess_wind=False, assess_current=False),
                 VESSELS["research"].model_copy(update={"ice_limit": 1.}))
    edge = RouteGraph(grid).edge((7, 2, 0), (7, 3))
    assert edge and edge.arrival == (7, 3, 5)


def test_edge_exposure_includes_forecast_bins_between_endpoints():
    scenario = build(method="deterministic")
    sic = np.zeros_like(scenario.sic)
    sic[:, 1, 7, 2:4] = .5
    grid = field(replace(scenario, sic=sic, x_m=scenario.x_m * 2.4,
                         assess_icebergs=False, assess_wind=False, assess_current=False),
                 VESSELS["research"])
    edge = RouteGraph(grid).edge((7, 2, 0), (7, 3))
    assert edge and edge.arrival == (7, 3, 2)
    assert edge.loss[0] == pytest.approx(2 * (.5 / grid.vessel.ice_limit)**2)


def test_exact_reference_bounds_all_candidate_objectives():
    result = exact_routing(config("evaluation")["exact_routing"])
    assert result["feasible_terminal_paths"] > 1
    for metrics in result["objectives"].values():
        assert metrics["exact_path"][-1][:2] == (1, 4)
        assert metrics["exact_score"] <= metrics["approximate_score"] + 1e-12


def test_voi_control_identifies_decision_signal_and_accounts_for_cost():
    result = decision_control(config("evaluation")["voi_control"])["policies"]
    choice = result["decision_aware"]
    assert choice["observation_counts"]["regime_signal"] == choice["observations"] > 0
    assert choice["mean_regret_including_cost"] > choice["mean_regret"]
    assert choice["mean_regret_including_cost"] < result["none"]["mean_regret"]
