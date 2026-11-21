"""Check archived forecast object availability and official iceberg target coverage."""

import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen

import pandas as pd
from pyproj import Transformer

from polaris.data import Mode, SourceTime, config, eligible, sha256, write_json
from polaris.public_forcing import download

GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
RTOFS = "https://noaa-nws-rtofs-pds.s3.amazonaws.com"
USNIC = "https://usicecenter.gov"
TARGET_LEADS = (24, 48, 72)


def forecast_metadata(item: tuple[datetime, int, str]) -> dict:
    issue, lead, provider = item
    cycle = issue - timedelta(days=1)
    stamp = cycle.strftime("%Y%m%d")
    fhr = 24 + lead
    if provider == "GFS":
        url = f"{GFS}/gfs.{stamp}/00/atmos/gfs.t00z.pgrb2.0p25.f{fhr:03}"
    else:
        url = f"{RTOFS}/rtofs.{stamp}/rtofs_glo_2ds_f{fhr:03}_diag.nc"
    valid = issue + timedelta(hours=lead)
    record = {"provider": provider, "url": url, "benchmark_issue_at": issue.isoformat(),
              "forecast_cycle_at": cycle.isoformat(), "forecast_hour": fhr,
              "valid_at": valid.isoformat(), "benchmark_lead_hours": lead}
    try:
        with urlopen(Request(url, method="HEAD"), timeout=15) as response:
            timestamp = response.headers.get("Last-Modified")
            available = max(cycle, parsedate_to_datetime(timestamp).astimezone(UTC)) if timestamp else None
            return {**record, "http_status": response.status,
                    "http_release_at": available.isoformat() if available else None,
                    "eligible_by_issue": eligible(SourceTime(valid, available, "forecast"), issue, Mode.REALISTIC),
                    "etag": response.headers.get("ETag"), "bytes": int(response.headers.get("Content-Length", "0"))}
    except HTTPError as error:
        if error.code != 404:
            raise
        return {**record, "http_status": 404, "eligible_by_issue": False}


def official_tracks() -> dict:
    region = config("region")
    start, end = [datetime.fromisoformat(region[key]) for key in ("nrt_start", "nrt_end")]
    url = f"{USNIC}/Products/DisplaySearchResults?" + urlencode({
        "searchText": "IcebergProducts", "searchProduct": "Antarctic Icebergs CSV",
        "startDate": start.strftime("%m/%d/%Y"), "endDate": end.strftime("%m/%d/%Y"),
    })
    response, metadata = download(url)
    links = sorted(set(re.findall(
        r'href="(/File/DownloadArchive\?prd=\d+)"[^>]*>AntarcticIcebergs_(\d{8})\.csv</a>',
        response.decode(),
    )))
    if not links:
        raise ValueError("USNIC listing returned no public iceberg CSV vintages.")
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    west, south, east, north = region["historical_bounds_m"]
    snapshots = []
    fixes: set[tuple[str, datetime]] = set()
    for path, stamp in links:
        content, source = download(urljoin(USNIC, path))
        csv = pd.read_csv(BytesIO(content))
        x, y = project.transform(csv.Longitude.to_numpy(), csv.Latitude.to_numpy())
        selected = csv[(x >= west) & (x <= east) & (y >= south) & (y <= north)]
        positions = []
        listing_day = datetime.strptime(stamp, "%Y%m%d")
        for _, row in selected.iterrows():
            observed = datetime.strptime(row["Last Update"], "%m/%d/%Y")
            if observed > listing_day:
                raise ValueError(f"Iceberg observation postdates the listed CSV vintage: {stamp}")
            identifier = str(row["Iceberg"])
            fixes.add((identifier, observed))
            positions.append({"iceberg_id": identifier, "observation_date": observed.date().isoformat(),
                              "lon": float(row["Longitude"]), "lat": float(row["Latitude"])})
        snapshots.append({**source, "listed_report_date": listing_day.date().isoformat(),
                          "regional_positions": positions})
    return {
        "archive_listing": metadata, "snapshots": snapshots, "snapshot_count": len(snapshots),
        "exact_short_lead_pairs": {str(lead): sum((berg, day + timedelta(hours=lead)) in fixes
                                                for berg, day in fixes) for lead in TARGET_LEADS},
        "unique_regional_fixes": len(fixes), "regional_icebergs": sorted({berg for berg, _ in fixes}),
        "snapshots_with_http_modification_timestamp": sum(bool(item["last_modified"]) for item in snapshots),
    }


def run(archive: Path) -> dict:
    issue_index = archive / "nrt_issue_index.csv"
    rows = pd.read_csv(issue_index)
    issues = [datetime.fromisoformat(t) for t in rows[rows["split"] == "test"].issued_at]
    tasks = [(issue, lead, provider) for issue in issues for lead in TARGET_LEADS for provider in ("GFS", "RTOFS")]
    with ThreadPoolExecutor(max_workers=10) as pool:
        metadata = list(pool.map(forecast_metadata, tasks))
    report = {
        "scope": "public forecast object and iceberg observation feasibility audit",
        "decision_issues": len(issues), "issue_index_sha256": sha256(issue_index),
        "forecast_objects": metadata,
        "object_counts": {provider: {
            "eligible": sum(item["provider"] == provider and item["eligible_by_issue"] for item in metadata),
            "requested": sum(item["provider"] == provider for item in metadata),
        } for provider in ("GFS", "RTOFS")},
        "usnic": official_tracks(),
        "limitations": [
            "Forecast responses were queried with HEAD. Full forecast values and variables were not retrieved or validated.",
            "Original within-day publication times are not established by dated USNIC report names alone.",
            "Feasible provider overlap does not supply the matched iceberg targets needed for joint route validation.",
        ],
    }
    write_json(archive / "operational_archive_audit.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/archive"))
    result = run(parser.parse_args().archive)
    print(result["object_counts"], result["usnic"]["exact_short_lead_pairs"])
