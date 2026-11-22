import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from fastapi.testclient import TestClient
from numcodecs import Blosc

from polaris.api import app
from polaris.data import ROOT, Mode, SourceTime, load_forcing, sha256
from polaris.issued_sic import choose_record, release_time, replay_cached
from polaris.public_forcing import Array, PublicStore
from polaris.retrospective_routes import observe_path, training_corridor
from polaris.routing import Route

ARCHIVE = ROOT / "data/archive"


def report(name: str) -> dict:
    return json.loads((ARCHIVE / name).read_text())


def test_noaa_release_gate_uses_latest_timestamp_and_excludes_unknown():
    created, end = "2026-09-06T12:12:30Z", "2026-09-01T23:59:59Z"
    assert release_time(created, end, None) is None
    ready_at = release_time(created, end, "Sun, 06 Sep 2026 12:12:31 GMT")
    assert ready_at == datetime(2026, 9, 6, 12, 12, 31, tzinfo=UTC)
    latest = SourceTime(datetime.fromisoformat(end), ready_at, "observation")
    prior = SourceTime(datetime(2026, 8, 31, 23, 59, tzinfo=UTC),
                       datetime(2026, 9, 5, 12, tzinfo=UTC), "observation")
    assert choose_record([prior, latest], datetime(2026, 9, 6, tzinfo=UTC)) == 0
    assert choose_record([prior, latest], datetime(2026, 9, 7, tzinfo=UTC)) == 1
    assert choose_record([prior, latest], datetime(2026, 9, 2, tzinfo=UTC)) is None


def test_public_array_surface_uses_selected_elevation_and_decodes_fill(monkeypatch):
    compressor = Blosc(cname="lz4")
    encoded = {
        "uo/0.1.0.0": compressor.encode(np.array([[[[5, -32767], [7, 9]]]], dtype="<i2")),
        "uo/0.1.0.1": compressor.encode(np.array([[[[11, 13], [15, 17]]]], dtype="<i2")),
    }
    store = PublicStore("https://test.invalid")
    monkeypatch.setattr(store, "read", encoded.__getitem__)
    array = Array(store, "uo", {
        "zarr_format": 2, "order": "C", "filters": None, "compressor": compressor.get_config(),
        "shape": [1, 2, 2, 4], "chunks": [1, 1, 2, 2], "fill_value": -32767, "dtype": "<i2",
    }, {"_ARRAY_DIMENSIONS": ["time", "elevation", "latitude", "longitude"], "scale_factor": .1})
    result = array.surface(0, np.array([[0, 0, 1]]), np.array([[0, 1, 3]]), surface_level=1)
    np.testing.assert_allclose(result, np.array([[.5, np.nan, 1.7]]))


def test_prescribed_forcing_remains_ineligible_for_issue_time_replay():
    path = ARCHIVE / "prescribed_forcing.nc"
    meta = report("prescribed_forcing.manifest.json")
    assert meta["sha256"] == sha256(path)
    issue = datetime(2023, 9, 1, tzinfo=UTC)
    assert load_forcing(path, issue, Mode.REALISTIC).sizes["time"] == 0
    assert load_forcing(path, issue, Mode.PRESCRIBED).sizes["time"] == 76
    report_data = report("prescribed_iceberg_metrics.json")
    for name, digest in report_data["output_digests"].items():
        assert sha256(ARCHIVE / name) == digest
    assert all(group["n"] > 0 for group in report_data["matched_iceberg_by_lead_hours"].values())


def test_nrt_publication_audit_and_training_only_control_selection():
    audit = pd.read_csv(ARCHIVE / "nrt_issue_index.csv")
    rows = audit[audit.input_available_at.notna()]
    assert (pd.to_datetime(rows.input_available_at, utc=True) <= pd.to_datetime(rows.issued_at, utc=True)).all()
    source = report("nrt_source_manifest.json")
    assert sha256(ARCHIVE / "nrt_sic_cube.nc") == source["cube"]["sha256"]
    known = {row["sha256"] for row in source["products"]}
    assert set(rows.input_sha256).issubset(known)
    with xr.open_dataset(ARCHIVE / "nrt_sic_cube.nc", engine="h5netcdf") as cube:
        choice = training_corridor(cube, audit)
        assert choice is not None
        changed = audit.copy()
        changed.loc[changed["split"] != "train", "input_observation_day"] = "2000-01-01"
        assert training_corridor(cube, changed) == choice


def test_cached_issue_reconstruction_reproduces_original_cutoff_index(tmp_path):
    result = replay_cached(ARCHIVE, tmp_path)
    assert result["replay_index"]["sha256"] == sha256(ARCHIVE / "nrt_issue_index.csv")
    assert result["mode"] == "issue-time-realistic"
    assert all({"coverage", "absolute_coverage_error", "mean_width"} <= set(lead["interval_80"])
               for lead in result["sic_by_lead_hours"].values())


def test_route_exposure_abstains_if_realized_grid_is_missing():
    issue = datetime(2026, 10, 10, tzinfo=UTC)
    route = Route(((0, 0, 0), (0, 1, 1)), issue, 25., 2., 25., np.array([0.]), ())
    cube = xr.Dataset({"sic": (("time", "y", "x"), np.array([[[.2, np.nan]]]))},
                      coords={"time": [np.datetime64("2026-10-10")]})
    result = observe_path(route, cube, .87)
    assert result == {"realized_sic_exposure_index_hours": None,
                      "observed_sic_limit_reached": None, "edges_with_missing_truth": 1}
    cube.sic.values[0, 0, 1] = .3
    assert observe_path(route, cube, .87)["realized_sic_exposure_index_hours"] == pytest.approx(
        (.2 / .87)**2 + (.3 / .87)**2)


def test_historical_reports_and_sic_only_route_provenance():
    mapping = {"prescribed-iceberg-drift": "prescribed-forcing", "issue-time-sic": "issue-time-realistic",
               "issue-time-sic-routes": "issue-time-realistic"}
    client = TestClient(app)
    for model_id, provenance in mapping.items():
        result = client.get(f"/model/{model_id}")
        assert result.status_code == 200
        assert result.json()["report"]["mode"] == result.json()["provenance"] == provenance
    routes = report("nrt_route_metrics.json")
    route_file: Path = ARCHIVE / routes["case_file"]["name"]
    assert sha256(route_file) == routes["case_file"]["sha256"]
    cases = json.loads(route_file.read_text())
    planned = [case for case in cases if case["status"] == "planned_sic_only"]
    assert planned, "A training-selected control exercises the actual route path."
    assert any(case["status"] == "endpoint_blocked_or_unassessed" for case in cases)
    for case in planned:
        forecast = case["forecast"]
        assert "ICEBERGS_NOT_ASSESSED" in forecast["warnings"]
        assert forecast["provenance"] == "issue-time-realistic"
        assert forecast["tail_exposure"] == pytest.approx(forecast["expected_exposure"])
        assert datetime.fromisoformat(case["input_available_at"]) <= datetime.fromisoformat(case["issued_at"])


def test_operational_archive_audit_distinguishes_forecast_files_and_missing_targets():
    audit = report("operational_archive_audit.json")
    assert audit["issue_index_sha256"] == sha256(ARCHIVE / "nrt_issue_index.csv")
    for item in audit["forecast_objects"]:
        if item["eligible_by_issue"]:
            assert datetime.fromisoformat(item["http_release_at"]) <= datetime.fromisoformat(
                item["benchmark_issue_at"])
    assert audit["usnic"]["snapshot_count"] > 0
    assert audit["usnic"]["exact_short_lead_pairs"] == {"24": 0, "48": 0, "72": 0}
