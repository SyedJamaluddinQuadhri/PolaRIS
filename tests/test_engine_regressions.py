from dataclasses import replace
from datetime import timedelta

import numpy as np
import pytest

from polaris.decision import evaluate
from polaris.hazard import VESSELS, field, query
from polaris.routing import RouteGraph, optimize
from polaris.scenarios import ISSUE, REGION, build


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
