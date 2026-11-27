from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from polaris.calibration import interval_diagnostics, issue_radius, regime_radii, sic_regime
from polaris.data import ROOT, SourceTime
from polaris.forecast import empirical_radius
from polaris.forecast_calibration import ForecastCase, as_of_cases, forecast_calibration_report


def test_issue_radius_keeps_small_and_large_grids_as_separate_cases():
    errors = np.zeros((5, 12))
    errors[-1] = [.45, -.50, *([np.nan] * 10)]
    assert empirical_radius(errors, .80) == 0
    assert issue_radius(errors, .80) == (.50, 5)
    assert issue_radius(errors, .80, min_cells=3) == (0, 4)
    assert issue_radius(np.full((2, 3), np.nan), .80) == (None, 0)


def test_regime_radii_use_forecast_state_and_fallback_when_issue_support_is_sparse():
    prediction = np.tile([.05] * 5 + [.4] * 5 + [.9] * 5, (4, 1))
    errors = np.tile([.02] * 5 + [.3] * 5 + [.1] * 5, (4, 1))
    errors[2:, -5:] = np.nan
    results = regime_radii(prediction, errors, .80, fallback=.2)
    assert results["open"] == {"radius": .02, "issue_count": 4, "finite_residual_cells": 20, "fallback": False}
    assert results["mixed"]["radius"] == .3 and not results["mixed"]["fallback"]
    assert results["compact"] == {"radius": .2, "issue_count": 2, "finite_residual_cells": 10, "fallback": True}
    np.testing.assert_array_equal(
        sic_regime(np.array([np.nan, -1., 0., .149, .15, .799, .8, 1., 1.1])),
        [-1, -1, 0, 0, 1, 1, 2, 2, -1],
    )


def test_scoring_counts_shared_finite_cells_and_penalizes_misses_on_both_sides():
    truth = np.array([[.1, .3, np.nan], [.8, .4, .5]])
    lower = np.array([[.2, .2, .2], [.2, .2, np.nan]])
    upper = np.array([[.6, .6, .6], [.6, .6, np.nan]])
    score = interval_diagnostics(truth, lower, upper, .8)
    assert score["n"] == 4 and score["issue_count"] == 2
    assert score["coverage"] == score["mean_issue_coverage"] == .5
    assert score["below_interval_fraction"] == score["above_interval_fraction"] == .25
    assert score["median_width"] == pytest.approx(.4)
    assert score["mean_interval_score"] == pytest.approx(.4 + (10 * (.1 + .2)) / 4)


def test_as_of_fit_excludes_late_or_unknown_labels_even_after_valid_time():
    cutoff = datetime(2026, 10, 16, tzinfo=UTC)
    prior = cutoff - timedelta(days=1)
    cutoff_sources = [
        SourceTime(prior, cutoff, "observation"),
        SourceTime(prior, cutoff + timedelta(seconds=1), "observation"),
        SourceTime(prior, None, "observation"),
        SourceTime(cutoff + timedelta(days=1), cutoff, "observation"),
    ]
    earlier_cases = [ForecastCase(prior, 0, j) for j in range(len(cutoff_sources))]
    current_case = ForecastCase(cutoff, 0, 0)
    assert as_of_cases([*earlier_cases, current_case], cutoff_sources, cutoff) == [earlier_cases[0]]


def test_archive_reproduces_baseline_and_uses_common_untouched_test_cases():
    report = forecast_calibration_report(ROOT / "data/archive", ROOT / "data/evaluation/v2")["sic"]
    leads = report["by_lead_hours"]
    cutoff = report["calibration_label_cutoff"]
    assert {lead: item["as_of_calibration_issue_count"] for lead, item in leads.items()} == {
        "24": 13, "72": 12, "168": 8,
    }
    for item in leads.values():
        assert len(item["held_out_cases"]) == 13
        assert all(row["input_available_at"] <= row["issued_at"] < row["target_available_at"]
                   for row in item["held_out_cases"])
        assert all(row["target_available_at"] <= cutoff for row in item["as_of_calibration_cases"])
        assert all(row["target_available_at"] > cutoff for row in item["excluded_validation_cases"])
        for methods in item["levels"].values():
            sample_counts = {score["overall"]["n"] for score in methods.values()}
            assert len(sample_counts) == 1 and next(iter(sample_counts)) > 0
    assert [leads[lead]["levels"]["80"]["frozen_retrospective_pool"]["overall"]["coverage"] for lead in leads] == (
        pytest.approx([.488, .550, .651], abs=.0005)
    )
