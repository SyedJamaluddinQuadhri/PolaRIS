import hashlib
import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from polaris.c1_acquisition import Fix, current_evidence_ok, forecast_clock_ok, track_reasons
from scripts.acquire_c1 import PACK
from scripts.verify_c1_acquisition import verify, verify_manifest

ISSUE = datetime(2026, 11, 5, 18, tzinfo=UTC)
TARGET = ISSUE + timedelta(hours=24)


def fix(at, published, berg="D33A", lon=-55.0):
    return Fix(berg, at.date(), at, published, lon, -64.0)


def test_same_id_timed_verification_keeps_future_truth_out_of_origin_set():
    origin = fix(ISSUE - timedelta(hours=12), ISSUE)
    truth = fix(TARGET, TARGET + timedelta(days=2))
    assert track_reasons([truth, origin, origin], "D33A", ISSUE, 24) == []
    assert "NO_RELEASE_VERIFIED_TIMED_ORIGIN" in track_reasons([truth], "D33A", ISSUE, 24)
    for release in (None, ISSUE + timedelta(seconds=1)):
        late = fix(ISSUE - timedelta(hours=12), release)
        assert "NO_RELEASE_VERIFIED_TIMED_ORIGIN" in track_reasons([late, truth], "D33A", ISSUE, 24)
    other = fix(TARGET, TARGET, berg="D33D")
    day_only = Fix("D33A", TARGET.date(), None, None, -55., -64.)
    assert track_reasons([origin, other, day_only], "D33A", ISSUE, 24) == ["NO_SAME_ID_TIMED_TARGET"]


def test_rejects_conflicting_fixes_and_stale_origin():
    t = ISSUE - timedelta(hours=96, seconds=1)
    versions = [fix(t, ISSUE), fix(t, ISSUE, lon=-52.), fix(TARGET, TARGET), fix(TARGET, TARGET, lon=-52.)]
    assert set(track_reasons(versions, "D33A", ISSUE, 24)) == {
        "CONFLICTING_ORIGIN", "ICEBERG_OBSERVATION_TOO_OLD", "CONFLICTING_TARGET"}
    with pytest.raises(ValueError, match="precedes observation"):
        fix(ISSUE, ISSUE - timedelta(seconds=1))


@pytest.mark.parametrize("kind,cycle,release,valid,depth,north,ok", [
    ("forecast", ISSUE, ISSUE, TARGET, 0.49, 0., True),
    ("hindcast", ISSUE, ISSUE, TARGET, 0.49, 0., False),
    ("forecast", None, ISSUE, TARGET, 0.49, 0., False),
    ("forecast", ISSUE, None, TARGET, 0.49, 0., False),
    ("forecast", ISSUE, TARGET, TARGET, 0.49, 0., False),
    ("forecast", ISSUE, ISSUE, ISSUE, 0.49, 0., False),
    ("forecast", ISSUE, ISSUE, TARGET, 50., 0., False),
    ("forecast", ISSUE, ISSUE, TARGET, 0.49, None, False),
    ("forecast", ISSUE, ISSUE, TARGET, 0.49, float("nan"), False),
])
def test_vector_requires_issued_local_numeric_pair(kind, cycle, release, valid, depth, north, ok):
    sample = {"uo": 0., "vo": north, "depth_m": depth}
    assert current_evidence_ok(kind, cycle, release, valid, ISSUE, 24, sample) == ok


def test_naive_clock_and_mutated_source_rejected(tmp_path):
    with pytest.raises(ValueError, match="Timezone"):
        forecast_clock_ok(ISSUE.replace(tzinfo=None), ISSUE, TARGET, ISSUE, 24)
    (tmp_path / "field").write_bytes(b"b")
    (tmp_path / "manifest.json").write_text(json.dumps({"field": {
        "bytes": 1, "sha256": hashlib.sha256(b"a").hexdigest()}}))
    with pytest.raises(ValueError, match="integrity"):
        verify_manifest(tmp_path)


@pytest.mark.skipif(not all(shutil.which(c) for c in ("gdalinfo", "gdallocationinfo")),
                    reason="native GRIB verification requires GDAL CLI")
def test_frozen_provider_files_offline(tmp_path: Path):
    audit = verify(PACK, tmp_path)
    assert audit["candidate_horizon_rows"] == 12
    assert audit["eligible_joint_origins"] == 0
    assert audit["same_berg_day_pairs"] == {"24": 0, "48": 0, "72": 0}
    for row in audit["forcing"]:
        assert row["wind"]["issue_eligible_vector_cells"] == audit["grid_cells"] == 1408
        assert row["ocean"]["rtofs_header_and_binary_by_issue"]
        assert not row["ocean"]["verified_issued_vector_at_ids"]
        assert all(p["is_hindcast"] and not p["archived_by_issue"] for p in row["ocean"]["copernicus_objects"])
    samples = audit["forcing"][0]["ocean"]["copernicus_decoded_samples"]
    assert {p["berg"] for p in samples} == {"D33A", "D33D"}
    scores = json.loads((tmp_path / "sic_persistence.json").read_text())
    assert len(scores) == 6
    assert all(0 < s["n"] <= s["input_finite_water_cells"] and 0 <= s["mae"] <= s["rmse"] <= 1
               and datetime.fromisoformat(s["input_available_at"]) <= datetime.fromisoformat(s["issue"])
               for s in scores)
