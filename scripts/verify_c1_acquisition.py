"""Offline verification of the frozen provider files and the preregistered SIC fallback."""

import argparse
import csv
import json
import re
import subprocess
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import xarray as xr
from pyproj import Transformer

from polaris.c1_acquisition import Fix, current_evidence_ok, forecast_clock_ok, track_reasons
from polaris.data import ROOT, SourceTime, config, sensor_tracks, sha256, sic_arrays, write_json
from polaris.evaluate import sample_metrics
from polaris.historical_eligibility import distinct_pairs
from polaris.issued_sic import choose_record, release_time
from polaris.quality import EXCLUDED_EVIDENCE_REASONS, freshness_reason
from scripts.acquire_c1 import PACK, development_current_points
from scripts.c1_native_current import sample_native_current
from scripts.probe_issued_forcing import get_messages

OUTPUT = ROOT / "data/evaluation/scientific_validation/c1_acquisition"


def verify_manifest(root: Path) -> dict:
    records = json.loads((root / "manifest.json").read_text())
    names = {p.name for p in root.iterdir()} - {"manifest.json"}
    if names != set(records):
        raise ValueError("Evidence pack has missing or unregistered files")
    for name, rec in records.items():
        path = root / name
        if path.stat().st_size != rec["bytes"] or sha256(path) != rec["sha256"]:
            raise ValueError(f"Asset integrity failure: {name}")
    return records


def publication(record: dict) -> datetime | None:
    return parsedate_to_datetime(record["last_modified"]) if record["last_modified"] else None


def tracks(root: Path, bounds: list[int]) -> list[tuple[date, str, Fix]]:
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    reports = []
    for path in sorted(root.glob("AntarcticIcebergs_*.csv")):
        report_day = datetime.strptime(path.stem.split("_")[1], "%Y%m%d").date()
        with path.open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                day = datetime.strptime(row["Last Update"], "%m/%d/%Y").date()
                fix = Fix(row["Iceberg"].strip().upper(), day, None, None,
                          float(row["Longitude"]), float(row["Latitude"]))
                if fix.day > report_day:
                    raise ValueError("USNIC observation date after report date")
                x, y = project.transform(fix.lon, fix.lat)
                if bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                    reports.append((report_day, path.name, fix))
    return reports


def sic_fields(root: Path, records: dict, xs: np.ndarray, ys: np.ndarray) -> dict:
    fields = {}
    with xr.open_dataset(root / "surface-mask.nc", engine="h5netcdf", mask_and_scale=False) as mask:
        meanings = dict(zip(mask.surface_type.attrs["flag_meanings"].split(),
                            mask.surface_type.attrs["flag_values"], strict=True))
        for path in sorted(root.glob("sic_pss25_*.nc")):
            day = datetime.strptime(path.name.split("_")[2], "%Y%m%d").date()
            with xr.open_dataset(path, engine="h5netcdf", mask_and_scale=False) as ds:
                if (mask.attrs["geospatial_bounds_crs"] != ds.attrs["geospatial_bounds_crs"]
                        or not np.array_equal(mask.x, ds.x) or not np.array_equal(mask.y, ds.y)):
                    raise ValueError("Invalid SIC mask alignment")
                end = ds.attrs["time_coverage_end"]
                start = datetime.fromisoformat(ds.attrs["time_coverage_start"])
                if start.date() != day or datetime.fromisoformat(end).date() != day:
                    raise ValueError("Invalid SIC daily coverage")
            values, _, _, created, selection = sic_arrays(path, xs, ys, day)
            available = release_time(created, end, records[path.name]["last_modified"])
            values[mask.surface_type.values[selection] != meanings["ocean"]] = np.nan
            fields[day] = (SourceTime(datetime.fromisoformat(end), available, "observation"),
                           values, path.name)
    return fields


def wind(root: Path, records: dict, key: str, issue: datetime, lead: int, coords: str,
         shape: tuple[int, ...]) -> tuple[dict, np.ndarray]:
    cycle = issue.replace(hour=0)
    valid = issue + timedelta(hours=lead)
    fhr = (valid - cycle) // timedelta(hours=1)
    name = key + "-wind.idx"
    ranges = get_messages((root / name).read_text(), fhr)
    support = np.ones(shape, dtype=bool)
    components = {}
    tags = set()
    for var, interval in ranges.items():
        file = key + "-" + var + ".grib2"
        path, rec = root / file, records[file]
        tags.add((rec["etag"], rec["url"]))
        meta = json.loads(subprocess.check_output(["gdalinfo", "-json", str(path)]))
        band, = meta["bands"]
        info = band["metadata"][""]
        ref = datetime.fromtimestamp(int(info["GRIB_REF_TIME"]), UTC)
        vt = datetime.fromtimestamp(int(info["GRIB_VALID_TIME"]), UTC)
        if (list(interval) != rec["range"] or not rec["etag"] or rec["url"] + ".idx" != records[name]["url"]
                or info["GRIB_UNIT"] != "[m/s]" or info["GRIB_ELEMENT"] != var
                or int(info["GRIB_FORECAST_SECONDS"]) != fhr * 3600 or ref != cycle or vt != valid
                or not band["description"].startswith("10[m] HTGL")
                or meta["stac"]["proj:projjson"]["type"] != "GeographicCRS"):
            raise ValueError(f"GRIB metadata mismatch: {file}")
        data = subprocess.check_output(["gdallocationinfo", "-wgs84", "-valonly", str(path)],
                                       input=coords, text=True)
        values = np.array([float(v) for v in data.split()]).reshape(shape)
        ok = np.isfinite(values) & (values != band.get("noDataValue"))
        released = publication(rec)
        support &= ok & forecast_clock_ok(ref, released, vt, issue, lead)
        components[var] = {"file": file, "last_modified": rec["last_modified"],
                           "valid_cells": int(ok.sum())}
    if len(tags) != 1:
        raise ValueError("Wind components came from different objects or vintages")
    return ({"cycle": cycle.isoformat(), "forecast_hour": fhr, "valid_at": valid.isoformat(),
             "components": components, "issue_eligible_vector_cells": int(support.sum())}, support)


def ocean(root: Path, records: dict, key: str, issue: datetime, lead: int) -> dict:
    valid = issue + timedelta(hours=lead)
    listing = ElementTree.parse(root / (key + "-cop.xml"))
    prefix = listing.findtext("{*}Prefix") or ""
    if not prefix.endswith(valid.strftime("/%Y/%m/glo12_rg_6h-i_%Y%m%d-%Hh_")) or (
            listing.findtext("{*}IsTruncated") != "false"):
        raise ValueError("Incomplete or mismatched Copernicus listing")
    products = []
    samples = []
    issued_samples = []
    for item in listing.findall("{*}Contents"):
        name = str(item.findtext("{*}Key"))
        if not name.startswith(prefix):
            raise ValueError("Wrong valid time in native current listing")
        modified = datetime.fromisoformat(str(item.findtext("{*}LastModified")))
        if key == "development-24":
            stac = json.loads((root / "copernicus-current.json").read_text())
            expected_url = stac["assets"]["native"]["href"].split("/native/")[0] + "/" + name

            def cached(first: int, last: int) -> bytes:
                filename = f"{key}-cop-{first}-{last}.bin"
                rec = records[filename]
                if (rec["url"] != expected_url or rec["range"] != [first, last]
                        or rec["etag"] != item.findtext("{*}ETag")):
                    raise ValueError("Cached HDF5 range does not match the listed object")
                return (root / filename).read_bytes()

            samples = sample_native_current(int(str(item.findtext("{*}Size"))), cached,
                                            development_current_points(root, issue, config("c1_acquisition")["bounds_m"]),
                                            valid)
            # Native release-day suffixes do not establish a forecast-generation hour.
            kind = "hindcast" if "_hcst_" in name else "unverified"
            issued_samples = [p["berg"] for p in samples if current_evidence_ok(
                kind, None, modified, valid, issue, lead, p)]
        products.append({"file": name, "last_modified": modified.isoformat(),
                         "is_hindcast": "_hcst_" in name, "archived_by_issue": modified <= issue})
    header = key + "-surface.b"
    cycle = issue.replace(hour=0)
    fhr = (valid - cycle) // timedelta(hours=1)
    text = (root / header).read_text()
    if not re.search(r"^\s*3\s+'yrflag", text, re.M):
        raise ValueError("Unexpected HYCOM calendar")
    for var in ("u-vel.", "v-vel."):
        matched = re.search(r"^" + re.escape(var) + r"\s+=\s+\d+\s+([\d.]+)\s+1\s", text, re.M)
        if not matched or datetime(1900, 12, 31, tzinfo=UTC) + timedelta(days=float(matched[1])) != valid:
            raise ValueError("Layer-one vector or HYCOM valid time mismatch")
    head = key + "-surface-head.json"
    if not records[head]["url"].endswith(f"/rtofs.{cycle:%Y%m%d}/rtofs_glo.t00z.f{fhr:02}.archs.a.tgz"):
        raise ValueError("Wrong RTOFS forecast object")
    metadata = {k.lower(): v for k, v in json.loads((root / head).read_text()).items()}
    if records[header]["url"] != records[head]["url"].replace(".a.tgz", ".b"):
        raise ValueError("HYCOM header and binary refer to different products")
    return {"copernicus_objects": products, "rtofs_cycle": cycle.isoformat(), "rtofs_forecast_hour": fhr,
            "rtofs_valid": valid.isoformat(), "rtofs_verified_layers": ["u-vel. layer 1", "v-vel. layer 1"],
            "rtofs_binary_last_modified": records[head]["last_modified"],
            "rtofs_header_and_binary_by_issue": all(
                forecast_clock_ok(cycle, publication(records[n]), valid, issue, lead) for n in (header, head)),
            "rtofs_global_compressed_bytes": int(metadata["content-length"]),
            "copernicus_decoded_samples": samples, "verified_issued_vector_at_ids": issued_samples}


def verify(root: Path, output: Path) -> dict:
    records = verify_manifest(root)
    cfg = config("c1_acquisition")
    bounds, step = cfg["bounds_m"], cfg["grid_step_m"]
    xs, ys = np.arange(bounds[0], bounds[2] + 1, step), np.arange(bounds[1], bounds[3] + 1, step)
    lon, lat = Transformer.from_crs(3031, 4326, always_xy=True).transform(*np.meshgrid(xs, ys))
    coords = "".join(f"{a} {b}\n" for a, b in zip(lon.flat, lat.flat, strict=True))
    stac = json.loads((root / "copernicus-current.json").read_text())["properties"]
    for var, standard in (("uo", "eastward"), ("vo", "northward")):
        elem = stac["cube:variables"][var]
        if elem["unit"] != "m s-1" or elem["standardName"] != standard + "_sea_water_velocity":
            raise ValueError("Unexpected Copernicus current units or axes")
    depth = stac["cube:dimensions"]["elevation"]
    if depth["unit"] != "m" or not -1 < max(depth["extent"]) <= 0:
        raise ValueError("Missing near-surface Copernicus level")
    reports = tracks(root, bounds)
    dates = [date.fromisoformat(v) for v in cfg["snapshot_window"]]
    byu = {sensor: len(sensor_tracks(root / "byu-v8.zip", dates, bounds, sensor))
           for sensor in ("nic", "ascat")}
    if any(byu.values()):
        raise ValueError("New original BYU observations require review before combining track sources")
    fields = sic_fields(root, records, xs, ys)
    days = sorted(fields)
    mask_release = publication(records["surface-mask.nc"])
    raw = [{"file": p, "report_date": d.isoformat(), "id": f.berg, "update_day": f.day.isoformat(),
            "lon": f.lon, "lat": f.lat} for d, p, f in reports]
    fixes = {f for _, _, f in reports}
    pairs = {str(h): distinct_pairs({(f.berg, f.day) for f in fixes}, h) for h in cfg["leads_hours"]}
    ledger: list[dict] = []
    forcing, fallback = [], []
    xy = Transformer.from_crs(4326, 3031, always_xy=True)
    for split, stamp in cfg["issues"].items():
        issue = datetime.fromisoformat(stamp)
        if mask_release is None or mask_release > issue:
            raise ValueError("Mask not evidenced by issue")
        # Report dates define the candidate census only; no unpublished fix becomes a forecast input.
        earlier = [f for d, _, f in reports if d < issue.date()]
        index = choose_record([fields[d][0] for d in days], issue)
        source = None if index is None else fields[days[index]]
        empty = np.full(lon.shape, np.nan)
        values = empty if source is None else source[1]
        age = None if source is None else (issue - source[0].valid_at).total_seconds() / 3600
        sic_reason = freshness_reason("sic", age)
        if sic_reason in EXCLUDED_EVIDENCE_REASONS:
            values = empty
        for lead in cfg["leads_hours"]:
            target = issue + timedelta(hours=lead)
            key = f"{split}-{lead}"
            w, wind_mask = wind(root, records, key, issue, lead, coords, lon.shape)
            ocean_row = ocean(root, records, key, issue, lead)
            truth = fields[target.date()]
            context = {"split": split, "issue": stamp, "lead_h": lead, "target": target.isoformat()}
            sic = {"input": source[2] if source else None,
                   "input_available_at": source[0].available_at.isoformat() if source else None,
                   "input_age_hours_from_coverage_end": age, "freshness": sic_reason,
                   "input_finite_water_cells": int(np.isfinite(values).sum()), "target_daily_file": truth[2]}
            forcing.append({**context, "sic": sic, "wind": w, "ocean": ocean_row})
            fallback.append({**context, **sic, **sample_metrics(truth[1] - values)})
            for berg in sorted({f.berg for f in earlier}):
                latest = max((f for f in earlier if f.berg == berg), key=lambda fix: fix.day)
                x, y = xy.transform(latest.lon, latest.lat)
                cell = int(np.argmin(abs(ys - y))), int(np.argmin(abs(xs - x)))
                reasons = track_reasons(list(fixes), berg, issue, lead)
                if not np.isfinite(values[cell]):
                    reasons.append("SIC_INPUT_UNSUPPORTED_AT_LISTED_LOCATION")
                if not wind_mask[cell]:
                    reasons.append("WIND_UNAVAILABLE_AT_LISTED_LOCATION")
                # Even the latest possible time on this reported day predates the freshness cutoff.
                day_end = datetime.combine(latest.day + timedelta(days=1), datetime.min.time(), UTC)
                min_age = max(0., (issue - day_end).total_seconds() / 3600)
                if freshness_reason("iceberg", min_age) == "ICEBERG_OBSERVATION_TOO_OLD":
                    reasons.append("LISTED_ICEBERG_DAY_DEFINITELY_TOO_OLD")
                if berg not in ocean_row["verified_issued_vector_at_ids"]:
                    reasons.append("NO_DECODED_ISSUED_NEAR_SURFACE_CURRENT")
                ledger.append({**context, "berg": berg, "latest_listed_update_day": latest.day.isoformat(),
                               "observed_at": None, "published_at": None, "minimum_listed_age_h": min_age,
                               "cell_yx": list(cell),
                               "target_calendar_day_reported": any(f.berg == berg and f.day == target.date()
                                                                   for f in fixes),
                               "eligible": not reasons, "exclusions": reasons})
    result = {"config_sha256": sha256(ROOT / "configs/c1_acquisition.json"),
              "manifest_sha256": sha256(root / "manifest.json"), "asset_count": len(records),
              "grid_cells": lon.size, "copernicus_shallowest_depth_m": -max(depth["extent"]),
              "regional_usnic_rows": raw, "same_berg_day_pairs": pairs, "byu_original_regional_rows": byu,
              "forcing": forcing, "candidate_horizon_rows": len(ledger),
              "eligible_horizon_rows": sum(r["eligible"] for r in ledger),
              "eligible_joint_origins": len({(r["issue"], r["berg"]) for r in ledger if r["eligible"]})}
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "eligibility.json", result)
    write_json(output / "ledger.json", ledger)
    write_json(output / "sic_persistence.json", fallback)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PACK)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    audit = verify(args.source, args.output)
    print(f"{audit['asset_count']} assets, {audit['candidate_horizon_rows']} candidate rows, "
          f"{audit['eligible_joint_origins']} eligible joint origins")
