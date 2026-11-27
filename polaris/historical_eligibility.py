"""Offline eligibility census. Counts evidence and eligibility, without fitting or scoring models."""

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer

from polaris.data import Mode, SourceTime, chronological_splits, config, eligible, sha256
from polaris.historical_drift import LEADS as DRIFT_LEADS
from polaris.issued_sic import LEADS as SIC_LEADS
from polaris.issued_sic import cached_vintages, choose_record
from polaris.quality import freshness_reason, valid_sic
from polaris.retrospective_routes import OBJECTIVES, release_aligned_offset, validate_issue_index


def checked(path: Path, digest: str) -> Path:
    if sha256(path) != digest:
        raise ValueError(f"Archive digest mismatch: {path.name}")
    return path


def read_json(path: Path):
    return json.loads(path.read_text())


def colocated(cube: xr.Dataset, day: date, x: float, y: float, *, forcing: bool = False) -> bool:
    """Require support on the exact UTC day, inside the projected grid, at the nearest cell."""
    if cube.attrs.get("crs") != "EPSG:3031":
        raise ValueError("Track and field coordinates must use EPSG:3031.")
    if not (cube.x.values[0] <= x <= cube.x.values[-1] and cube.y.values[0] <= y <= cube.y.values[-1]):
        return False
    if np.datetime64(day) not in cube.time.values:
        return False
    cell = cube.isel(x=int(np.abs(cube.x.values - x).argmin()), y=int(np.abs(cube.y.values - y).argmin()))
    if bool(cell.land.item()):
        return False
    cell = cell.sel(time=np.datetime64(day))
    if forcing:
        if cube.attrs.get("mode") != Mode.PRESCRIBED:
            raise ValueError("Four-field overlap requires the prescribed archive.")
        features = cell.feature_cube
        vectors = features.sel(feature=["wind_east", "wind_north", "current_east", "current_north"])
        return bool(valid_sic(features.sel(feature="sic").item()) and np.isfinite(vectors.values).all())
    return bool(valid_sic(cell.sic.item()))


def distinct_pairs(fixes: set[tuple[str, date]], lead: int) -> int:
    """Calendar-day matches within a named track. A dated report alone cannot establish issue time."""
    if lead <= 0 or lead % 24:
        raise ValueError("Date-only fixes require positive whole-day leads.")
    return sum((berg, day + timedelta(hours=lead)) in fixes for berg, day in fixes)


def object_support(records: list[dict], issue: datetime, lead: int, provider: str) -> str:
    """Recheck cycle, release and exact valid time. Object metadata never establish grid coverage."""
    matches = [r for r in records if r["provider"] == provider
               and datetime.fromisoformat(r["benchmark_issue_at"]) == issue and r["benchmark_lead_hours"] == lead]
    if not matches:
        return "not_audited"
    if len(matches) != 1:
        raise ValueError("Ambiguous forecast-object record.")
    row = matches[0]
    valid = datetime.fromisoformat(row["valid_at"])
    cycle = datetime.fromisoformat(row["forecast_cycle_at"])
    if valid != issue + timedelta(hours=lead) or valid != cycle + timedelta(hours=row["forecast_hour"]):
        raise ValueError("Forecast object valid time disagrees with the audited lead or cycle.")
    released = row.get("http_release_at")
    ready = (row["http_status"] == 200 and released is not None and cycle <= issue
             and eligible(SourceTime(valid, datetime.fromisoformat(released), "forecast"), issue, Mode.REALISTIC))
    if ready != row["eligible_by_issue"]:
        raise ValueError("Forecast release evidence disagrees with the archived cutoff.")
    return "metadata_only" if ready else "unavailable_at_issue"


def regional_fixes(cube: xr.Dataset, audit: dict) -> tuple[set[tuple[str, date]], dict]:
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    fixes: set[tuple[str, date]] = set()
    supported = set()
    for report in audit["snapshots"]:
        for row in report["regional_positions"]:
            day = date.fromisoformat(row["observation_date"])
            if day > date.fromisoformat(report["listed_report_date"]):
                raise ValueError("Fix postdates its source report.")
            key = row["iceberg_id"], day
            fixes.add(key)
            if colocated(cube, day, *project.transform(row["lon"], row["lat"])):
                supported.add(key)
    return fixes, {"reports": len(audit["snapshots"]), "named_bergs": sorted({b for b, _ in fixes}),
                   "regional_fix_days_by_id": len(fixes), "with_same_day_valid_sic": len(supported),
                   "reports_with_release_metadata": sum(bool(r["last_modified"]) for r in audit["snapshots"]),
                   "same_berg_exact_day_pairs": {h: distinct_pairs(fixes, h) for h in DRIFT_LEADS}}


def prescribed_overlap(archive: Path) -> dict:
    archive_manifest = read_json(archive / "source_manifest.json")
    drift = read_json(archive / "prescribed_iceberg_metrics.json")
    for name, digest in {**archive_manifest["products"], **drift["output_digests"]}.items():
        checked(archive / name, digest)
    forcing = read_json(archive / "prescribed_forcing.manifest.json")
    checked(archive / "prescribed_forcing.nc", forcing["sha256"])
    output = {}
    fixes_by_sensor = {}
    with xr.open_dataset(archive / "prescribed_feature_cube.nc", engine="h5netcdf") as src:
        cube = src.load()
    for name in ("iceberg_tracks", "scatterometer_tracks"):
        table = pd.read_csv(archive / f"{name}.csv")
        fixes = {(r.iceberg_id, date.fromisoformat(r.observation_date)) for r in table.itertuples()
                 if r.observation_quality != "implausible_jump"
                 and colocated(cube, date.fromisoformat(r.observation_date), r.x_m, r.y_m, forcing=True)}
        fixes_by_sensor[name] = fixes
        output[name] = {"rows": len(table), "named_bergs": table.iceberg_id.nunique(),
                        "with_release_time": int(table.available_at.notna().sum()),
                        "fixes_with_sic_wind_current": len(fixes),
                        "both_ends_supported_day_pairs": {h: distinct_pairs(fixes, h) for h in DRIFT_LEADS}}
    cases = pd.read_csv(archive / "prescribed_iceberg_cases.csv")
    supported = fixes_by_sensor["scatterometer_tracks"]
    splits = {}
    for split, group in cases.groupby("split"):
        pairs = group[[(r.iceberg_id, date.fromisoformat(r.observation_day)) in supported
                       and (r.iceberg_id, date.fromisoformat(r.target_day)) in supported for r in group.itertuples()]]
        splits[split] = {"endpoints_by_lead": group.groupby("lead_hours").size().to_dict(),
                         "also_colocated_at_both_ends": pairs.groupby("lead_hours").size().to_dict(),
                         "unique_origins": len(group.drop_duplicates(["iceberg_id", "observation_day"])),
                         "issue_days": group.observation_day.nunique(), "bergs": sorted(group.iceberg_id.unique()),
                         "complete_three_lead_origins": int((group.groupby(["iceberg_id", "observation_day"])
                                                             .lead_hours.nunique() == len(DRIFT_LEADS)).sum())}
    day_ledger = []
    for split, window in read_json(archive / "split_manifest.json").items():
        for stamp in window["issue_dates"]:
            day = date.fromisoformat(stamp)
            origins = {berg for berg, d in supported if day == d}
            day_ledger.append({
                "origin_day": stamp, "split": split, "colocated_ascat_origins": sorted(origins),
                "dated_pairs_by_lead": {h: sorted(b for b in origins if (b, day + timedelta(hours=h)) in supported)
                                        for h in DRIFT_LEADS},
                "drift_cases_after_qa_by_lead": (
                    cases[(cases.split == split) & (cases.observation_day == stamp)]
                    .groupby("lead_hours").size().to_dict() if split != "train" else None),
            })
    return {"mode": Mode.PRESCRIBED, "dates": len(cube.time), "sensors": output, "by_origin_day": day_ledger,
            "shared_supported_berg_days_across_sensors": len(set.intersection(*fixes_by_sensor.values())),
            "archived_drift_cases": splits}


def route_evidence(archive: Path, reports: Path) -> dict:
    """Bind each existing route decision to the exact source files used to compute it."""
    by_issue: dict = defaultdict(dict)
    for schedule in ("archived-midnight", "training-release-aligned"):
        directory = reports / schedule
        report = read_json(directory / "nrt_route_metrics.json")
        for name, digest in report["inputs"].items():
            checked(archive / name, digest)
        cases = read_json(checked(directory / "nrt_route_cases.json", report["case_file"]["sha256"]))
        for row in cases:
            key = (row["corridor"], row["objective"])
            group = by_issue[datetime.fromisoformat(row["issued_at"])]
            if key in group:
                raise ValueError("Duplicate route decision.")
            group[key] = row
    return by_issue


def issue_census(archive: Path, reports: Path) -> tuple[pd.DataFrame, dict]:
    manifest = read_json(archive / "nrt_source_manifest.json")
    with xr.open_dataset(checked(archive / "nrt_sic_cube.nc", manifest["cube"]["sha256"]), engine="h5netcdf") as src:
        cube = src.load()
    days, products, sources = cached_vintages(cube, manifest)
    calendar = {d: i for i, d in enumerate(days)}
    static, = [p for p in manifest["products"] if "observation_date" not in p]
    mask_ready = parsedate_to_datetime(static["http_last_modified"])
    audit = read_json(archive / "operational_archive_audit.json")
    index = pd.read_csv(checked(archive / "nrt_issue_index.csv", audit["issue_index_sha256"]))
    validate_issue_index(index, days, products, sources)
    offset, _ = release_aligned_offset(index, sources)
    first_calibration = datetime.fromisoformat(index[index.split == "validation"].issued_at.min())
    first_test = datetime.fromisoformat(index[index.split == "test"].issued_at.min())
    fixes, iceberg = regional_fixes(cube, audit["usnic"])
    routes = route_evidence(archive, reports)
    corridors = [*config("region")["nrt_route_corridors"], "training-selected-control"]
    expected_routes = {(c, m) for c in corridors for m in OBJECTIVES}
    rows = []
    for entry in index.itertuples():
        midnight = datetime.fromisoformat(entry.issued_at)
        for issue in ([midnight, midnight + offset] if entry.split == "test" else [midnight]):
            if mask_ready > issue:
                raise ValueError("The applied static mask was unavailable at issue.")
            selected = choose_record(sources, issue)
            source = sources[selected] if selected is not None else None
            age = (issue - source.valid_at).total_seconds() / 3600 if source else None
            mask = (valid_sic(cube.sic.values[selected]) & ~cube.land.values.astype(bool)
                    if selected is not None else np.zeros(cube.land.shape, dtype=bool))
            digest = products[selected]["sha256"] if selected is not None else None
            row = {"split": entry.split, "issue_utc": issue.isoformat(), "sic_input_sha256": digest,
                   "sic_valid_end": source.valid_at.isoformat() if source else None,
                   "sic_available_at": source.available_at.isoformat() if source and source.available_at else None,
                   "sic_age_hours": age, "sic_freshness": freshness_reason("sic", age) or "fresh",
                   "valid_input_water_cells": int(mask.sum()), "water_cells": int((cube.land.values == 0).sum())}
            for h in SIC_LEADS:
                target_day = (issue + timedelta(hours=h)).date()
                i = calendar[target_day]
                target = sources[i]
                if target_day.isoformat() != getattr(entry, f"target_{h}h_date"):
                    raise ValueError("Indexed SIC target disagrees with the forecast lead.")
                if target_day <= issue.date() or target.valid_at <= issue or eligible(target, issue, Mode.REALISTIC):
                    raise ValueError("Verification target overlaps issue-time inputs.")
                row[f"target_{h}h_day"] = target_day.isoformat()
                row[f"target_{h}h_release"] = target.available_at.isoformat() if target.available_at else None
                common = int((mask & valid_sic(cube.sic.values[i])).sum())
                row[f"target_{h}h_common_cells"] = common
                row[f"training_{h}h_fit_eligible"] = bool(entry.split == "train" and common
                                                          and eligible(target, first_calibration, Mode.REALISTIC))
                row[f"calibration_{h}h_fit_eligible"] = bool(entry.split == "validation" and common
                                                               and eligible(target, first_test, Mode.REALISTIC))
            origin_ids = {b for b, d in fixes if d == issue.date()}
            paired_ids = set()
            for h in DRIFT_LEADS:
                targets = {b for b, d in fixes if d == (issue + timedelta(hours=h)).date()}
                paired_ids.update(origin_ids & targets)
                row[f"usnic_future_ids_{h}h"] = "|".join(sorted(targets))
                for provider in ("GFS", "RTOFS"):
                    row[f"{provider}_{h}h"] = object_support(audit["forecast_objects"], issue, h, provider)
            if entry.split == "test":
                if set(routes.get(issue, {})) != expected_routes:
                    raise ValueError("Held-out issue lacks the complete route decision set.")
                for (corridor, mode), case in routes[issue].items():
                    if case.get("input_sha256") != digest or case["data_availability_cutoff"] != issue.isoformat():
                        raise ValueError("Route decision and selected issue-time vintage disagree.")
                    verified = case.get("realized", {}).get("realized_sic_exposure_index_hours") is not None
                    row[f"{corridor}_{mode}"] = "planned_and_verified_sic" if verified else (
                        case["primary_failure"] or "planned_without_truth")
            # This inventory contains dated USNIC positions and HEAD responses only.
            # Dated pairs give an upper bound before publication, timing, forcing and
            # route gates. A surviving date match would require a separate timed audit.
            blockers = ["NO_TIMED_BERG_TARGET", "NO_TIMED_ISSUED_BERG_FIX"]
            if not paired_ids:
                blockers.append("NO_SAME_BERG_DATE_PAIR")
            if not mask.any():
                blockers.append("NO_ELIGIBLE_SIC_INPUT")
            if row["sic_freshness"] in ("SIC_OBSERVATION_TOO_OLD", "SIC_OBSERVATION_UNAVAILABLE"):
                blockers.append("SIC_EVIDENCE_EXCLUDED")
            # HEAD metadata record no validated numeric forcing cells at any lead.
            blockers.append("NO_DECODED_WIND_CURRENT")
            if entry.split == "test" and not any(routes[issue][key]["status"] == "planned_sic_only"
                                                 for key in expected_routes):
                blockers.append("NO_FEASIBLE_SIC_ROUTE")
            row["joint_status"] = ("excluded_no_same_berg_date_pair" if not paired_ids
                                   else "unverified_timed_inputs_and_targets")
            row["dated_pair_ids_any_lead"] = "|".join(sorted(paired_ids))
            row["joint_blockers"] = "|".join(blockers)
            rows.append(row)
    return pd.DataFrame(rows), {"usnic_2026": iceberg, "mask_available_at": mask_ready.isoformat(),
                                "nrt_splits": chronological_splits(days)}
