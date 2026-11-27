"""Check GPS source lineage and measure dated deployment displacements offline."""

import argparse
import csv
import html
import io
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import xarray as xr
from pyproj import Geod, Transformer

from polaris.data import NSIDC, ROOT, config, sha256, sic_arrays, write_json
from scripts.acquire_c1 import PACK as SOURCE_PACK
from scripts.acquire_c1 import Archive
from scripts.verify_c1_acquisition import verify_manifest

PACK = ROOT / "data/acquisition/c1_telemetry"
OUTPUT = ROOT / "data/evaluation/scientific_validation/iceberg_telemetry.json"
CATALOG = "https://www.usap-dc.org/view/dataset/609350"
ENDPOINTS = "https://doi.pangaea.de/10.1594/PANGAEA.854974?format=textfile"
GEOD = Geod(ellps="WGS84")


def links(catalog: str, role: str) -> list[str]:
    return re.findall(r'data_' + role + r'"\s+data-url="([^"]+)"', catalog)


def table_rows(path: Path) -> list[dict[str, str]]:
    table = path.read_text().split("*/", 1)[1].strip()
    return list(csv.DictReader(io.StringIO(table), delimiter="\t"))


def sic_name(day: date) -> str:
    if day.year != 2002:
        raise ValueError("Verify the sensor for an additional study year")
    return f"sic_pss25_{day:%Y%m%d}_F13_v06r00.nc"


def acquire(root: Path) -> None:
    pack = Archive(root)
    catalog = pack.fetch("usap_catalog.html", CATALOG)
    pack.fetch("guide.pdf", "https://www.usap-dc.org/readme/609350")
    pack.fetch("wendpoints.tab", ENDPOINTS)
    for url in links(catalog.read_text(), "preview"):
        if url.endswith(".txt"):
            pack.fetch(url.rsplit("/", 1)[-1] + ".html", url)
    cfg = config("c1_acquisition")
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    for row in table_rows(root/"wendpoints.tab"):
        pair = dated_endpoint(row, cfg["bounds_m"], project)
        if pair["coordinate_status"] == "unflagged" and pair["calendar_days"]*24 in cfg["leads_hours"]:
            for field in ("deployment", "last_transmission"):
                day = date.fromisoformat(pair[field])
                name = sic_name(day)
                pack.fetch(name, f"{NSIDC}south/daily/{day.year}/{name}")



def dated_endpoint(row: dict[str, str], bounds: list[int], project: Transformer) -> dict:
    start = date.fromisoformat(row["Date/time start (date of deployment)"])
    end = date.fromisoformat(row["Date/time end (last date of transmission)"])
    if end < start:
        raise ValueError("Transmission ended before deployment")
    coords = [row[k] for k in ("Longitude", "Latitude", "Longitude 2", "Latitude 2")]
    result = {"ordinal": int(row["Ord No"]), "transmitter": row["ID"], "deployment": start.isoformat(),
              "last_transmission": end.isoformat(), "calendar_days": (end-start).days,
              "endpoint_displacement_km": None, "both_endpoints_inside_study_box": None,
              "coordinate_status": "publisher_flagged_or_missing", "time_precision": "day"}
    if any(not value or value.startswith("?") for value in coords):
        return result
    x0, y0, x1, y1 = map(float, coords)
    if not all(-180 <= v <= 180 for v in (x0, x1)) or not all(-90 <= v < 0 for v in (y0, y1)):
        raise ValueError("Invalid Antarctic location")
    result["start_lonlat"] = [x0, y0]
    result["end_lonlat"] = [x1, y1]
    xy = [project.transform(x0, y0), project.transform(x1, y1)]
    result.update(endpoint_displacement_km=GEOD.inv(x0, y0, x1, y1)[2] / 1000,
                  both_endpoints_inside_study_box=all(bounds[0] <= x <= bounds[2]
                                                      and bounds[1] <= y <= bounds[3] for x, y in xy),
                  coordinate_status="unflagged")
    return result


def sample_day(root: Path, day: date, lonlat: list[float], project: Transformer, mask: xr.Dataset) -> dict:
    path = root / sic_name(day)
    x, y = project.transform(lonlat[0], lonlat[1])
    values, flags, temporal, created, index = sic_arrays(path, np.array([x]), np.array([y]), day)
    with xr.open_dataset(path, engine="h5netcdf", mask_and_scale=False) as ds:
        if (mask.attrs["geospatial_bounds_crs"] != ds.attrs["geospatial_bounds_crs"]
                or not np.array_equal(mask.x, ds.x) or not np.array_equal(mask.y, ds.y)):
            raise ValueError("SIC and ancillary grids disagree")
    meanings = dict(zip(mask.surface_type.attrs["flag_meanings"].split(),
                        mask.surface_type.attrs["flag_values"], strict=True))
    water = mask.surface_type.values[index].item() == meanings["ocean"]
    value = float(values.item())
    return {"day": day.isoformat(), "file": path.name, "created_at": created,
            "cell_yx": [int(i.item()) for i in index], "water": bool(water),
            "qa_flag": int(flags.item()), "temporal_flag": int(temporal.item()),
            "sic_fraction": value if water and np.isfinite(value) else None}


def verify(root: Path, output: Path) -> dict:
    records = verify_manifest(root)
    catalog = (root/"usap_catalog.html").read_text()
    downloads = links(catalog, "download")
    previews = {}
    for url in links(catalog, "preview"):
        if not url.endswith(".txt"):
            continue
        name = url.rsplit("/", 1)[-1]
        path = root/(name+".html")
        if records[path.name]["url"] != url:
            raise ValueError("Preview does not match catalog")
        lines = [html.unescape(line) for line in re.findall(r'class="textline">(.*?)</p>', path.read_text(), re.S)]
        text = " ".join(lines).lower()
        if "common time line" not in text or "not interpolated" not in text or "matlab" not in text:
            raise ValueError("Unknown station processing lineage")
        previews[name] = {"preview_numeric_lines": sum(bool(re.match(r"^\s*\d{4}\s*,", line)) for line in lines),
                          "processing": "interpolated common time line", "scope": lines[0].strip()}
    if not previews or not downloads:
        raise ValueError("Missing USAP source inventory")
    cfg = config("c1_acquisition")
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    rows = [dated_endpoint(r, cfg["bounds_m"], project) for r in table_rows(root/"wendpoints.tab")]
    # A transmitted hardware ID can be reused on another iceberg after recovery.
    if len({(r["transmitter"], r["deployment"]) for r in rows}) != len(rows):
        raise ValueError("Conflicting deployment key")
    ids = Counter(str(r["transmitter"]) for r in rows)
    usable = [r for r in rows if r["endpoint_displacement_km"] is not None]
    leads = {str(h // 24): [r["ordinal"] for r in usable if r["calendar_days"] == h//24] for h in cfg["leads_hours"]}
    mask_path = SOURCE_PACK/"surface-mask.nc"
    mask_hash = sha256(mask_path)
    if mask_hash != json.loads((SOURCE_PACK/"manifest.json").read_text())[mask_path.name]["sha256"]:
        raise ValueError("Changed ancillary mask")
    colocations = []
    with xr.open_dataset(mask_path, engine="h5netcdf", mask_and_scale=False) as mask:
        for row in usable:
            if row["calendar_days"]*24 in cfg["leads_hours"]:
                colocations.append({"ordinal": row["ordinal"], **{
                    name: sample_day(root, date.fromisoformat(row[day]), row[ll], project, mask)
                    for name, day, ll in (("start", "deployment", "start_lonlat"),
                                          ("end", "last_transmission", "end_lonlat"))}})
    out = {"source_manifest_sha256": sha256(root/"manifest.json"), "ross_station_exports": previews,
           "catalog_files": [u.rsplit("/", 1)[-1] for u in downloads],
           "native_mat_files_listed": [u for u in downloads if u.lower().endswith(".mat")],
           "deployment_count": len(rows), "distinct_transmitters": len(ids),
           "reused_transmitter_count": sum(n > 1 for n in ids.values()),
           "unflagged_deployment_pairs": len(usable), "matched_calendar_days_to_ordinals": leads,
           "both_endpoints_in_frozen_region": sum(r["both_endpoints_inside_study_box"] is True for r in usable),
           "endpoints": rows}
    out["endpoint_sic"] = colocations
    out["ancillary_sha256"] = mask_hash
    out["sampling_rule_sha256"] = sha256(ROOT / "configs/c1_telemetry.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, out)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquire", action="store_true")
    parser.add_argument("--source", type=Path, default=PACK)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.acquire:
        acquire(args.source)
    summary = verify(args.source, args.output)
    print(summary["deployment_count"], "deployments;", summary["matched_calendar_days_to_ordinals"])
