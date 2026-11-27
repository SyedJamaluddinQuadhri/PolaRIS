import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from polaris.data import ROOT
from polaris.issued_sic import cached_vintages
from polaris.retrospective_routes import (
    connectivity_layers,
    corridor_connectivity,
    endpoint_checks,
    release_aligned_offset,
    score_routes,
    search_failure,
    sic_only_grid,
    validate_issue_index,
)
from polaris.routing import RouteGraph

ARCHIVE = ROOT / "data/archive"
ISSUE = datetime(2026, 10, 16, 14, tzinfo=UTC)


@pytest.fixture(scope="module")
def cube():
    with xr.open_dataset(ARCHIVE / "nrt_sic_cube.nc", engine="h5netcdf") as data:
        return data.load()


def test_archived_issue_index_checks_training_as_well_as_test(cube):
    manifest = json.loads((ARCHIVE / "nrt_source_manifest.json").read_text())
    days, inputs, sources = cached_vintages(cube, manifest)
    index = pd.read_csv(ARCHIVE / "nrt_issue_index.csv")
    validate_issue_index(index, days, inputs, sources)
    training_row = index[(index["split"] == "train") & index.input_observation_day.notna()].index[0]
    test_row = index[index["split"] == "test"].index[0]
    columns = ["input_observation_day", "input_available_at", "input_sha256"]
    index.loc[training_row, columns] = index.loc[test_row, columns]
    with pytest.raises(ValueError, match="latest eligible"):
        validate_issue_index(index, days, inputs, sources)


def test_vintage_validation_rejects_mislabeled_release(cube):
    manifest = json.loads((ARCHIVE / "nrt_source_manifest.json").read_text())
    manifest["products"][0]["used_available_at"] = manifest["products"][0]["coverage_end"]
    with pytest.raises(ValueError, match="release audit"):
        cached_vintages(cube, manifest)


def test_alternate_issue_hour_uses_training_releases_only(cube):
    manifest = json.loads((ARCHIVE / "nrt_source_manifest.json").read_text())
    _, _, sources = cached_vintages(cube, manifest)
    index = pd.read_csv(ARCHIVE / "nrt_issue_index.csv")
    expected = timedelta(hours=14), 26
    assert release_aligned_offset(index, sources) == expected
    training_end = datetime.fromisoformat(index[index["split"] == "train"].issued_at.max())
    changed = [replace(item, available_at=item.available_at + timedelta(hours=8))
               if item.available_at is not None and item.available_at > training_end else item for item in sources]
    assert release_aligned_offset(index, changed) == expected


def persistence_graph(sic, land, *, age=110., spacing=25_000):
    date = pd.Timestamp(ISSUE.date())
    data = xr.Dataset(
        {"sic": (("time", "y", "x"), sic[None]), "land": (("y", "x"), land)},
        coords={"time": [date], "x": np.arange(sic.shape[1]) * spacing, "y": np.arange(sic.shape[0]) * spacing},
    )
    return RouteGraph(sic_only_grid(data, date, ISSUE - timedelta(hours=age), ISSUE, "test-source"))


def test_endpoint_checks_keep_masks_missingness_and_vessel_limit_separate():
    sic = np.array([[np.nan, np.nan, .95, .1]])
    graph = persistence_graph(sic, np.array([[True, False, False, False]]), age=120 + 1 / 3600)
    assert endpoint_checks(graph, (0, 0))["failure_codes"] == ["GEOGRAPHIC_MASK", "SIC_OBSERVATION_TOO_OLD"]
    assert endpoint_checks(graph, (0, 1))["failure_codes"] == ["MISSING_SIC", "SIC_OBSERVATION_TOO_OLD"]
    assert endpoint_checks(graph, (0, 2))["failure_codes"] == ["VESSEL_ICE_LIMIT", "SIC_OBSERVATION_TOO_OLD"]
    assert endpoint_checks(graph, (0, 3))["failure_codes"] == ["SIC_OBSERVATION_TOO_OLD"]
    assert endpoint_checks(graph, (0, 4))["failure_codes"] == ["ENDPOINT_OUTSIDE_GRID"]
    boundary = persistence_graph(sic, np.array([[True, False, False, False]]), age=120)
    assert endpoint_checks(boundary, (0, 3))["eligible"]


@pytest.mark.parametrize(("barrier", "expected"), [
    ("land", "GEOGRAPHIC_DISCONNECTION"),
    ("missing", "SIC_COVERAGE_DISCONNECTION"),
    ("ice", "VESSEL_LIMIT_DISCONNECTION"),
    ("none", "NO_TIMED_PATH_WITHIN_HORIZON"),
])
def test_search_failure_distinguishes_spatial_barriers_from_the_time_horizon(barrier, expected):
    sic = np.full((3, 3), .1)
    land = np.zeros_like(sic, dtype=bool)
    if barrier == "land":
        land[:, 1] = True
    if barrier == "missing":
        sic[:, 1] = np.nan
    if barrier == "ice":
        sic[:, 1] = .95
    graph = persistence_graph(sic, land, spacing=1_000_000 if barrier == "none" else 25_000)
    start, goal = (1, 0), (1, 2)
    assert graph.valid(start, 0) and graph.valid(goal, 0)
    assert graph.shortest(start, goal, ISSUE, np.array([1., 0., 0., 0.])) is None
    topology = corridor_connectivity(connectivity_layers(graph), start, goal)
    assert search_failure(topology)[0] == expected


def test_midnight_failures_and_release_aligned_real_routes(tmp_path):
    midnight = score_routes(ARCHIVE, tmp_path / "midnight")
    assert midnight["diagnostics"]["attempts"] == 78
    assert midnight["diagnostics"]["search_attempts"] == 0
    assert midnight["diagnostics"]["overlapping_failure_counts"] == {
        "BLOCKED_ENDPOINT": 78, "SIC_OBSERVATION_TOO_OLD": 78, "VESSEL_ICE_LIMIT": 52,
    }
    assert sum(120 < item["vintage"]["input_age_hours"] < 121 for item in midnight["issues"]) == 8

    afternoon = score_routes(ARCHIVE, tmp_path / "afternoon", release_aligned=True)
    assert afternoon["issue_schedule"]["utc_hour"] == 14
    assert afternoon["corridors"] == midnight["corridors"]
    assert [item["issued_at"][:10] for item in afternoon["issues"]] == [
        item["issued_at"][:10] for item in midnight["issues"]
    ]
    assert afternoon["diagnostics"]["statuses"] == {
        "endpoint_blocked_or_unassessed": 64, "planned_sic_only": 14,
    }
    cases = json.loads((tmp_path / "afternoon" / afternoon["case_file"]["name"]).read_text())
    for row in cases:
        assert row["input_valid_at"] <= row["input_available_at"] <= row["issued_at"]
        if row["status"] == "planned_sic_only":
            assert row["input_age_hours"] <= afternoon["sic_age_exclusion_hours"] == 120
            assert row["realized"]["realized_sic_exposure_index_hours"] == 0
            assert row["corridor"] == "training-selected-control"
