import json
from datetime import UTC, datetime, timedelta

import pytest

from scripts.c1_operational_followup import SOURCE, run, scene_check


def test_scene_interval_is_distinct_from_publication_and_identity():
    issue = datetime(2026, 11, 5, 18, tzinfo=UTC)
    def scene(identity, start, release):
        return {"Id": identity, "Name": "S1C_EW_GRDM", "GeoFootprint": {"type": "Polygon"},
                "ContentDate": {"Start": start.isoformat(), "End": (start+timedelta(seconds=30)).isoformat()},
                "PublicationDate": release.isoformat()}
    target = issue + timedelta(days=1)
    rows = [scene("late", issue-timedelta(hours=3), issue+timedelta(seconds=1)),
            scene("available", issue-timedelta(hours=2), issue),
            scene("target", target-timedelta(seconds=15), target+timedelta(days=1))]
    r = scene_check({"@odata.count": 3, "value": rows}, issue, [24, 48])
    assert r["issue_available_scene_ids"] == ["available"]
    assert r["target_scene_ids"] == {"24": ["target"], "48": []}
    with pytest.raises(ValueError, match="Incomplete"):
        scene_check({"@odata.count": 4, "value": rows}, issue, [24])


def test_operational_pack_replays_without_network(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("offline replay attempted to reach a source")
    monkeypatch.setattr("scripts.acquire_c1.urlopen", forbidden)
    monkeypatch.setattr("scripts.c1_operational_followup.urlopen", forbidden)
    dest = tmp_path/"result.json"
    run(SOURCE, dest, False)
    data = json.loads(dest.read_text())
    patches = data["current_patches"]
    assert [p["model_lead_h"] for p in patches] == [42, 66, 90]
    for p in patches:
        assert p["issue_clock_eligible"] and p["valid_vector_cells"] == p["total_cells"] == 44
        assert all(s["has_vector"] for s in p["sampled_positions"].values())
        assert len(p["latitude_north"]) == 11 and len(p["longitude_east"]) == 4
    assert all(not any(r["target_scene_ids"].values()) for r in data["scene_census"])
    assert data["official_iceberg_chart"]["attribute_fields"] == ["id", "NAME"]
    assert set(data["official_iceberg_chart"]["chart_sites_lon_lat"]) == {"D33A", "D33D"}
    assert all(r["positions_as_printed"] for r in data["warnings"])
