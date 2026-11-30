from datetime import timedelta

import numpy as np
import pytest

from scripts.multiseason_sic import CFG, OUT, fit, read, score, windows


def test_registered_windows_have_complete_embargo():
    dates = windows()
    assert len(dates) == 8 and len(CFG["calibration"]) == 4
    for a, b in zip(dates, dates[1:]):
        assert a + timedelta(days=8) < b - timedelta(days=2)


def test_zero_error_quantiles_and_positive_floor_preserve_missing_mask():
    origin = np.full((4, 10), 0.9)
    target = origin.copy()
    target[:, -1] = 0.7
    target[:, 0] = np.nan
    row = (origin, origin, target)
    params = fit([row])
    assert params["compact"]["baseline"] == 0
    assert params["compact"]["floor"] == pytest.approx(0.2)
    assert params["compact"]["zero_fraction"] == pytest.approx(8 / 9)
    assert score(row, params, "baseline")["coverage"] == pytest.approx(8 / 9)
    assert score(row, params, "floor")["n"] == 36


def test_offline_calibration_tie_retains_baseline():
    lock = read(OUT / "fit.json")
    assert lock["blocks"] == CFG["calibration"]
    assert len(lock["folds"]) == 4
    assert all(f["baseline"] == f["floor"] for f in lock["folds"])
    assert lock["selected"] == "baseline"


def test_holdout_artifacts_share_cases_and_frozen_fit():
    from polaris.data import sha256

    report = read(OUT / "results.json")
    assert report["fit_sha256"] == sha256(OUT / "fit.json")
    for b in CFG["evaluation"]:
        path = OUT / (b + ".npz")
        assert read(path.with_suffix(".json"))["sha256"] == sha256(path)
        for h in CFG["leads_hours"]:
            rows = [r for r in report["windows"] if r["window"] == b and r["hours"] == h]
            assert {r["model"] for r in rows} == {"persistence", "cnn"}
            assert rows[0]["n"] == rows[1]["n"] > 0
