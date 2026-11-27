from dataclasses import replace

import numpy as np
import pytest

from polaris.coupling_ablation import (
    coupling_report,
    dependence_diagnostics,
    exposure_components,
    pairings,
)
from polaris.data import config
from polaris.evaluate import synthetic_truths
from polaris.hazard import VESSELS, field
from polaris.routing import Q, RouteGraph, cvar
from polaris.scenarios import ISSUE, LEADS, build, initial_iceberg_position


def test_pairing_preserves_trajectory_marginals_and_serial_dependence():
    scenarios = pairings("initial", 59, 24, [173, 341])
    coupled = scenarios["B2"]
    original = dependence_diagnostics(coupled.sic, coupled.iceberg_m, coupled.wind_m_s, coupled.current_m_s)
    assert original["pearson_by_lead_hours"]["72"]["domain_mean_sic__iceberg_north_displacement"] < -.4
    for name in ("B1", "B1-173", "B1-341"):
        independent = scenarios[name]
        np.testing.assert_array_equal(independent.sic, coupled.sic)
        np.testing.assert_array_equal(independent.wind_m_s, coupled.wind_m_s)
        np.testing.assert_array_equal(independent.current_m_s, coupled.current_m_s)
        assert sorted(track.tobytes() for track in independent.iceberg_m) == sorted(
            track.tobytes() for track in coupled.iceberg_m
        )
        changed = dependence_diagnostics(independent.sic, independent.iceberg_m,
                                         independent.wind_m_s, independent.current_m_s)
        assert changed["two_hour_anomaly_autocorrelation"] == pytest.approx(
            original["two_hour_anomaly_autocorrelation"]
        )
        assert changed["track_minus_wind_current_velocity_rms_m_s"] > original["track_minus_wind_current_velocity_rms_m_s"]


def test_member_hazard_covariance_reaches_the_route_cvar():
    # In this analytical fixture, both arrangements have the same marginal SIC and
    # tracks. Only the high-SIC member's association with the near track changes.
    shape = (2, len(LEADS), 1, 2)
    sic = np.broadcast_to(np.array([.08, .55])[:, None, None, None], shape).copy()
    tracks = np.broadcast_to(np.array([[150_000., 0.], [43_000., 0.]])[:, None], (2, len(LEADS), 2)).copy()
    zero = np.zeros_like(tracks)
    mask = np.zeros((1, 2), dtype=bool)
    coupled = replace(
        build("initial"), member_ids=("low", "high"), sic=sic, iceberg_m=tracks, wind_m_s=zero, current_m_s=zero,
        x_m=np.array([0., 1000.]), y_m=np.array([0.]), observed_sic=sic[:, 0].mean(axis=0),
        land=mask, restricted=mask, missing=mask, sic_age_h=np.full((1, 2), 7.),
    )
    b1 = replace(coupled, iceberg_m=tracks[::-1])
    vessel = VESSELS["research"]
    untreated = RouteGraph(field(replace(coupled, assess_icebergs=False), vessel))
    b2_route = RouteGraph(field(coupled, vessel)).replay(((0, 0), (0, 1)), ISSUE)
    b1_route = RouteGraph(field(b1, vessel)).replay(((0, 0), (0, 1)), ISSUE)
    assert b2_route is not None and b1_route is not None and b2_route.path == b1_route.path
    assert b2_route.loss.mean() == pytest.approx(b1_route.loss.mean())
    assert cvar(b2_route.loss, Q) > cvar(b1_route.loss, Q)
    for route in (b2_route, b1_route):
        components = exposure_components(route, untreated)
        assert components["total_variance"] == pytest.approx(components["total_variance_from_components"])
        assert components["members_with_iceberg_exposure"] == 1
    assert exposure_components(b2_route, untreated)["sic_forcing_iceberg_covariance"] > 0
    assert exposure_components(b1_route, untreated)["sic_forcing_iceberg_covariance"] < 0


def test_corrected_case_uses_the_same_initial_track_for_forecasts_and_heldout_truth():
    standard = build("update")
    truth_arrays, truth_fields = synthetic_truths(standard, VESSELS["research"], (72, 74))
    expected = np.broadcast_to(initial_iceberg_position("update"), (2, 2))
    np.testing.assert_array_equal(truth_arrays[1][:, 0], expected)
    for index, truth in enumerate(truth_fields):
        np.testing.assert_array_equal(truth.scenario.iceberg_m[0], truth_arrays[1][index])


def test_reduced_ablation_preserves_the_mean_and_scores_common_truth_dates():
    settings = config("coupling_ablation")
    reduced = {**settings, "designs": settings["designs"][:1], "vessels": ["research"],
               "additional_independent_seeds": [173], "tail_weight_multipliers": [0, 1]}
    result = coupling_report(reduced)
    row = result["route_experiments"][0]
    assert result["paired_summary"]["counts"]["comparisons"] == 4
    assert result["paired_summary"]["by_tail_weight_multiplier"][0]["different_timed_path"] == 0
    assert len(result["truth_block_ids_in_order"]) == 24
    assert row["paths"]
    for entry in row["paths"].values():
        assert len(entry["realized_exposure_by_block"]) == 24
        means = [m["expected_exposure"] for m in entry["forecasts"].values()]
        assert means == pytest.approx([means[0]] * len(means), abs=1e-10)
    with pytest.raises(ValueError, match="truth partition"):
        coupling_report({**reduced, "holdout_blocks": [71, 96]})
