from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
import xarray as xr

from polaris.data import ROOT
from polaris.historical_eligibility import (
    colocated,
    distinct_pairs,
    issue_census,
    object_support,
    prescribed_overlap,
)

DAY = date(2026, 10, 16)
ISSUE = datetime(2026, 10, 16, tzinfo=UTC)


def test_date_only_matches_respect_identity_and_cadence():
    fixes = {("A", DAY), ("B", DAY + timedelta(days=1)), ("A", DAY + timedelta(days=2))}
    assert distinct_pairs(fixes, 24) == 0
    assert distinct_pairs(fixes, 48) == 1
    with pytest.raises(ValueError):
        distinct_pairs(fixes, 36)


def test_spatial_overlap_rejects_clamping_mask_missing_and_other_dates():
    cube = xr.Dataset({"sic": (("time", "y", "x"), [[[0., np.nan], [.1, .2]]]),
                       "land": (("y", "x"), [[False, False], [True, False]])},
                      coords={"time": [np.datetime64(DAY)], "x": [0, 25_000], "y": [0, 25_000]},
                      attrs={"crs": "EPSG:3031"})
    assert colocated(cube, DAY, 0, 0)
    assert not colocated(cube, DAY, -1, 0)
    assert not colocated(cube, DAY, 25_000, 0)
    assert not colocated(cube, DAY, 0, 25_000)
    assert not colocated(cube, DAY + timedelta(days=1), 0, 0)


def test_forecast_head_audit_cannot_supply_numeric_or_shifted_forecast():
    row = {"provider": "GFS", "benchmark_issue_at": ISSUE.isoformat(), "benchmark_lead_hours": 24,
           "forecast_cycle_at": (ISSUE - timedelta(days=1)).isoformat(), "forecast_hour": 48,
           "valid_at": (ISSUE + timedelta(days=1)).isoformat(), "http_release_at": ISSUE.isoformat(),
           "http_status": 200, "eligible_by_issue": True}
    assert object_support([row], ISSUE, 24, "GFS") == "metadata_only"
    assert object_support([row], ISSUE + timedelta(hours=14), 24, "GFS") == "not_audited"
    late = {**row, "http_release_at": (ISSUE + timedelta(seconds=1)).isoformat(), "eligible_by_issue": False}
    assert object_support([late], ISSUE, 24, "GFS") == "unavailable_at_issue"
    with pytest.raises(ValueError, match="cutoff"):
        object_support([{**late, "eligible_by_issue": True}], ISSUE, 24, "GFS")
    with pytest.raises(ValueError, match="valid time"):
        object_support([{**row, "forecast_hour": 24}], ISSUE, 24, "GFS")


def test_real_inventory_preserves_gates_and_distinct_units():
    table, facts = issue_census(ROOT / "data/archive", ROOT / "data/evaluation/phase2")
    assert table.issue_utc.is_unique and len(table) == 71
    assert [int(table[f"calibration_{h}h_fit_eligible"].sum()) for h in (24, 72, 168)] == [13, 12, 8]
    assert facts["usnic_2026"]["same_berg_exact_day_pairs"] == {24: 0, 48: 0, 72: 0}
    assert table.joint_blockers.str.contains("NO_SAME_BERG_DATE_PAIR").all()
    test = table[table.split == "test"].set_index("issue_utc")
    assert test["training-selected-control_fast"].eq("planned_and_verified_sic").sum() == 7
    assert test.loc[ISSUE.isoformat(), "sic_age_hours"] > 120
    assert test.loc[ISSUE.isoformat(), "training-selected-control_fast"] == "SIC_OBSERVATION_TOO_OLD"


def test_prescribed_ledger_keeps_colocation_and_matched_hindcasts_separate():
    report = prescribed_overlap(ROOT / "data/archive")
    assert report["mode"] == "prescribed-forcing"
    assert len(report["by_origin_day"]) == 55
    assert report["sensors"]["scatterometer_tracks"]["with_release_time"] == 0
    test = report["archived_drift_cases"]["test"]
    assert test["also_colocated_at_both_ends"] == test["endpoints_by_lead"] == {24: 11, 48: 7, 72: 5}
    assert test["unique_origins"] == 12 and test["complete_three_lead_origins"] == 4
