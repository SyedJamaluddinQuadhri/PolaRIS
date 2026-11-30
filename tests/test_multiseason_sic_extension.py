import numpy as np
import pytest

from scripts.extend_multiseason_sic import METHODS, SETTINGS, score, weighted_quantiles
from scripts.multiseason_sic import windows


def test_calibration_quantiles_weight_each_window_equally():
    assert weighted_quantiles([np.zeros(100), np.ones(5)]) == [0, 1]


def test_scoring_credits_true_zero_width_and_masks_missing_cells():
    origin = np.array([[0.9, 0.4, np.nan, 0.9]])
    truth = np.array([[0.9, 0.2, 0.0, np.nan]])
    fit = {name: {"baseline": 0.0, "offsets": [-0.25, 0.0]} for name in ("open", "mixed", "compact")}
    results = {method: score((origin, origin, truth), fit, method) for method in METHODS}
    assert results["baseline"]["all"]["n"] == 2
    assert results["baseline"]["compact"]["zero_width_fraction"] == 1
    assert results["baseline"]["all"]["mean_interval_score"] == pytest.approx(1.0)
    assert results["asymmetric"]["all"]["mean_interval_score"] == pytest.approx(0.25)
    assert results["baseline"]["open"]["coverage"] is None


def test_extension_keeps_held_out_windows_separate():
    assert len(windows(SETTINGS)) == 8
    with pytest.raises(ValueError, match="Overlapping"):
        windows(dict(SETTINGS, evaluation=SETTINGS["calibration"]))
