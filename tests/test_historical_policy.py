from copy import deepcopy

import pytest

from polaris.historical_policy import historical_policy_report, summarize


@pytest.fixture(scope="module")
def replay():
    return historical_policy_report()


def test_frozen_real_data_policy_pairing(replay):
    rows = replay["cases"]
    assert len({(r["issued_at"], r["corridor"], r["objective"]) for r in rows}) == len(rows) == 156
    assert {r["issued_at"][11:13] for r in rows} == {"00", "14"}
    for r in rows:
        assert r["sic_valid_at"] <= r["sic_available_at"] <= r["issued_at"]
        assert not r["B3"]["unsupported"]
        if r["B2"]["unsupported"]:
            assert "SIC_OBSERVATION_TOO_OLD" in r["B2"]["warnings"]
            assert r["B2"]["public_expected_exposure"] is None
            assert r["B2"]["realized"]["edges_with_missing_truth"] == 0
        if r["corridor"] != "training-selected-control":
            assert all("VESSEL_ICE_LIMIT" in r[m]["abstention_reasons"] for m in ("B2", "B3"))
    summary = replay["overall"]
    assert summary["discordant_unsupported_B2_only"] == 38
    assert summary["unsupported_rate_difference_B3_minus_B2"] == pytest.approx(-38 / 156)
    assert summary["same_verified_schedule"] == summary["jointly_verified"] == 14
    assert summary["distinct_verified_issue_dates"] == 7
    assert summary["mean_paired_observed_exposure_difference_B3_minus_B2"] == 0


def test_missing_verification_preserves_selection_and_denominators(replay):
    row = deepcopy(next(r for r in replay["cases"] if r["B3"]["selected"]))
    row["B2"]["realized"]["realized_sic_exposure_index_hours"] = None
    result = summarize([row])
    assert result["jointly_selected"] == 1
    assert result["jointly_verified"] == 0
    assert result["mean_paired_observed_exposure_difference_B3_minus_B2"] is None
    assert result["mean_paired_eta_hours_difference_B3_minus_B2"] is None
    midnight = replay["by_clock"]["00"]
    assert midnight["policies"]["B3"]["unsupported_per_selection"] is None
    assert midnight["policies"]["B3"]["unsupported_per_attempt"] == 0
