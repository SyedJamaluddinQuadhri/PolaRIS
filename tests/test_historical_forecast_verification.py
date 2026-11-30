import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from pyproj import Transformer

from polaris.data import SourceTime
from polaris.historical_drift import geodesic_error
from scripts.prepare_verification_sic import quality_screen
from scripts.verify_historical_forecasts import RETRO, STRICT, ensemble_crps, interval, matched, verify


def test_daily_target_matching_uses_calendar_and_publication_clock():
    t = datetime(2026, 11, 16, tzinfo=UTC)
    times = [t - timedelta(days=2), t - timedelta(days=1), t + timedelta(days=3)]
    days = [d.date() for d in times]
    sources = [SourceTime(d, release, "observation") for d, release in zip(times, [t, None, times[-1]])]
    issue = [str(t.date())]
    cases, _ = matched(issue, days, sources, 72, times[-1])
    assert [(c.input_index, c.target_index) for c in cases] == [(0, 2)]
    assert matched(issue, days, sources, 24, times[-1]) == ([], issue)
    assert matched(issue, days, sources, 72, times[-1] - timedelta(seconds=1)) == ([], issue)
    with pytest.raises(ValueError, match="unique"):
        matched(issue, days * 2, sources * 2, 72, times[-1])


def test_ensemble_crps_missing_member_and_interval_scores():
    members = np.array([[0., 0.], [1., np.nan]])
    np.testing.assert_allclose(ensemble_crps(members, np.array([.5, .5])), [.25, np.nan])
    np.testing.assert_allclose(ensemble_crps(members[::-1], np.array([2., .5])), [1.25, np.nan])
    with pytest.raises(ValueError):
        ensemble_crps(members[:1], np.array([.5, .5]))
    scores = interval(np.array([[0., 1., np.nan]]), np.array([[0., 0., 0.]]),
                      np.array([[.5, .5, .5]]), .8)
    assert scores["n"] == 2 and scores["coverage"] == .5
    assert scores["mean_interval_score"] == pytest.approx(3.)
    assert interval(np.array([np.nan]), 0, 1, .8)["coverage"] is None


def test_geodesic_across_antimeridian():
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    a, b = (np.array(project.transform(lon, -70.)) for lon in (179.9, -179.9))
    assert geodesic_error(a, b) == pytest.approx(7.6373, abs=.001)


def test_frozen_offline_verification(tmp_path):
    verify(tmp_path)
    repeated = tmp_path / "repeat"
    verify(repeated)
    for f in repeated.iterdir():
        assert f.read_bytes() == (tmp_path / f.name).read_bytes(), f.name
    metrics = json.loads((tmp_path / "metrics.json").read_text())
    assert {r["category"] for r in metrics["strict_sic"].values()} == {STRICT}
    assert metrics["historical_baselines"]["category"] == RETRO
    assert metrics["synthetic"]["historical_cases"] == 0
    assert all(r["status"] == "NOT EVALUABLE" for r in metrics["exact_drift"])
    fit = json.loads((tmp_path / "fits.json").read_text())
    assert all(max(r["target_releases"]) <= "2026-10-16T00:00:00+00:00" for r in fit.values())


def test_zero_sic_requires_valid_water_flag_and_no_interpolation():
    result = quality_screen(np.array([0., 0., .1, .2, np.nan]), np.array([50, 50, 0, 50, 50]),
                            np.array([0, 1, 0, 0, 0]), np.array([0, 0, 0, 1, 0]))
    np.testing.assert_allclose(result, [0., np.nan, np.nan, np.nan, np.nan])
