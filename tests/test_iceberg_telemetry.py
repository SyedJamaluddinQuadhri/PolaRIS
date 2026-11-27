from pyproj import Transformer

from polaris.data import config
from scripts.verify_iceberg_telemetry import PACK, dated_endpoint, table_rows, verify


def test_suspect_coordinate_never_scored_as_stationary():
    rows = table_rows(PACK/"wendpoints.tab")
    record = dict(rows[0], **{"Latitude 2": "?-61.270"})
    item = dated_endpoint(record, config("c1_acquisition")["bounds_m"],
                          Transformer.from_crs(4326, 3031, always_xy=True))
    assert item["endpoint_displacement_km"] is None
    assert item["coordinate_status"] == "publisher_flagged_or_missing"


def test_offline_endpoint_and_source_lineage(tmp_path, monkeypatch):
    def forbid(*args, **kwargs):
        raise AssertionError("offline verification attempted a network request")
    monkeypatch.setattr("scripts.acquire_c1.urlopen", forbid)
    report = verify(PACK, tmp_path/"report.json")
    assert report["deployment_count"] == 51 and report["unflagged_deployment_pairs"] == 49
    assert report["reused_transmitter_count"] == 12
    assert report["matched_calendar_days_to_ordinals"] == {"1": [], "2": [], "3": [49]}
    pair, = report["endpoint_sic"]
    assert pair["ordinal"] == 49
    assert pair["start"]["sic_fraction"] == 0.23
    assert pair["end"]["sic_fraction"] == 0 and pair["end"]["water"]
    assert pair["end"]["qa_flag"] == 3 and pair["end"]["temporal_flag"] == 0
    assert report["native_mat_files_listed"] == []
    assert len(report["ross_station_exports"]) == 7
