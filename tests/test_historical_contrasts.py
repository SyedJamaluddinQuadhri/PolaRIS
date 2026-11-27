import numpy as np
import pytest

from polaris.historical_contrasts import forecast_contrasts, paired_difference


def test_paired_difference_checks_alignment_and_missingness():
    assert paired_difference([1., 2., 5.], [2., 2., 3.]) == {
        "pairs": 3, "mean_difference": pytest.approx(1 / 3), "lower": 1, "higher": 1, "tied": 1}
    assert paired_difference([], [])["mean_difference"] is None
    with pytest.raises(ValueError):
        paired_difference([1.], [])
    with pytest.raises(ValueError, match="finite"):
        paired_difference([np.nan], [1.])


def test_frozen_descriptive_forecast_endpoints():
    report = forecast_contrasts()
    sic = report["sic"]["by_lead_hours"][72]
    assert len(sic["issue_order"]) == 13 and sic["calibration_cases"] == 12
    regimes = sic["errors_by_issued_sic_regime"]
    assert sum(m["n"] for m in regimes.values()) == sic["persistence_errors"]["n"] == 14677
    contrast = sic["levels"]["80"]["difference_vs_as_of_pool"]
    assert contrast["as_of_issue_blocks"]["tied"] == 13
    assert contrast["as_of_regime_issue_blocks"]["mean_difference"] == pytest.approx(-.131569, abs=1e-6)
    drift = report["iceberg"]["by_lead_hours"][48]
    assert report["iceberg"]["mode"] == "prescribed-forcing"
    assert drift["difference_vs_velocity_km"]["wind_current"]["pairs"] == 7
    assert drift["difference_vs_velocity_km"]["wind_current"]["mean_difference"] == pytest.approx(15.697221)
    assert sum(r["pairs"] for r in drift["wind_current_difference_by_berg_km"].values()) == 7
