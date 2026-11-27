"""SIC persistence with retrospective cutoffs on NOAA/NSIDC near-real-time file vintages."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from polaris.data import (
    NSIDC,
    Mode,
    SourceTime,
    chronological_splits,
    config,
    eligible,
    fetch,
    sha256,
    sic_arrays,
    write_json,
)
from polaris.evaluate import sample_metrics
from polaris.forecast import calibration_metrics, empirical_radius

NRT = "https://noaadata.apps.nsidc.org/NOAA/G10016_V4/"
MASK_NAME = "G02202-ancillary-pss25-v06r00.nc"
LEADS = (24, 72, 168)


def release_time(created_at: str, coverage_end: str, http_last_modified: str | None) -> datetime | None:
    """Keep unknown publication dates out of the issue-time input set."""
    if http_last_modified is None:
        return None
    values = (datetime.fromisoformat(created_at), datetime.fromisoformat(coverage_end),
              parsedate_to_datetime(http_last_modified))
    if any(t.utcoffset() is None for t in values):
        raise ValueError("A release timestamp lacks a UTC offset.")
    return max(t.astimezone(UTC) for t in values)


def choose_record(records: list[SourceTime], issue: datetime) -> int | None:
    available = [i for i, item in enumerate(records) if eligible(item, issue, Mode.REALISTIC)]
    return max(available, key=lambda i: records[i].valid_at) if available else None


def report_for(values: np.ndarray, days: list[date], sources: list[SourceTime],
               inputs: list[dict], target: Path) -> dict:
    if len(sources) != len(days) or len(values) != len(days) or len(inputs) != len(days):
        raise ValueError("Observation days, source times, and input grids are misaligned.")
    split_manifest = chronological_splits(days)
    calendar = {day.isoformat(): i for i, day in enumerate(days)}
    audit: list[dict] = []
    pairs: dict[str, dict[int, list[tuple[int, int]]]] = {}
    for split, window in split_manifest.items():
        pairs[split] = {lead: [] for lead in LEADS}
        for issue_day in window["issue_dates"]:
            as_of = datetime.fromisoformat(issue_day).replace(tzinfo=UTC)
            match = choose_record(sources, as_of)
            issue_idx = calendar[issue_day]
            source = sources[match] if match is not None else None
            row = {
                "split": split, "issued_at": as_of.isoformat(),
                "input_observation_day": days[match].isoformat() if match is not None else None,
                "input_available_at": source.available_at.isoformat() if source and source.available_at else None,
                "input_age_days": (days[issue_idx] - days[match]).days if match is not None else None,
                "input_sha256": inputs[match]["sha256"] if match is not None else None,
            }
            for lead in LEADS:
                idx = issue_idx + lead // 24
                row[f"target_{lead}h_date"] = days[idx].isoformat()
                if match is not None:
                    pairs[split][lead].append((match, idx))
            audit.append(row)

    metrics = {}
    for lead in LEADS:
        batches = {}
        for split in ("validation", "test"):
            index = np.asarray(pairs[split][lead], dtype=int)
            if not len(index):
                raise ValueError(f"No issue-time eligible observations for {split}, lead {lead}.")
            batches[split] = (values[index[:, 0]], values[index[:, 1]])
        validate, validate_truth = batches["validation"]
        prediction, actual = batches["test"]
        output = {"test_issued_forecast_count": len(prediction), **sample_metrics(actual - prediction)}
        for level in (.8, .95):
            width = empirical_radius(validate_truth - validate, level)
            output[f"interval_{int(100 * level)}"] = {
                "validation_radius": width,
                **calibration_metrics(
                    actual, np.maximum(prediction - width, 0), np.minimum(prediction + width, 1), level
                ),
            }
        metrics[str(lead)] = output

    table = pd.DataFrame(audit)
    table_file = target / "nrt_issue_index.csv"
    table.to_csv(table_file, index=False)
    test_inputs = table[table["split"] == "test"].input_age_days.dropna()
    return {
        "mode": Mode.REALISTIC.value, "scope": "SIC persistence only",
        "issue_hour_utc": 0, "period": [days[0].isoformat(), days[-1].isoformat()],
        "availability_rule": "Latest exact file vintage with max(coverage end, creation, HTTP Last-Modified) at or before issue.",
        "sic_by_lead_hours": metrics,
        "test_input_age_days": {"min": int(test_inputs.min()), "median": float(test_inputs.median()),
                                "max": int(test_inputs.max())},
        "replay_index": {"name": table_file.name, "sha256": sha256(table_file)},
        "limitations": [
            "The archive provides retained near-real-time file vintages and HTTP modification timestamps. Original service uptime was not independently reconstructed.",
            "Held-out daily mean SIC grids serve as observation targets. The restricted QA mask is applied to inputs and targets.",
            "No contemporaneous iceberg or wind/current forecasts are used in this benchmark.",
        ],
    }


def cached_vintages(data: xr.Dataset, manifest: dict) -> tuple[list[date], list[dict], list[SourceTime]]:
    """Reconstruct release cutoffs and check them against the manifest and the cube."""
    dates = pd.DatetimeIndex(data.time.values)
    days = list(dates.date)
    products = [item for item in manifest["products"] if "observation_date" in item]
    records = {item["observation_date"]: item for item in products}
    if (not dates.equals(dates.normalize()) or days != sorted(set(days))
            or len(products) != len(records) or set(records) != {day.isoformat() for day in days}):
        raise ValueError("Cached SIC dates disagree with the retained source records.")
    inputs = [records[day.isoformat()] for day in days]
    sources = []
    for day, row in zip(days, inputs, strict=True):
        valid = datetime.fromisoformat(row["coverage_end"])
        ready = release_time(row["built_at"], row["coverage_end"], row["http_last_modified"])
        retained = datetime.fromisoformat(row["used_available_at"]) if row["used_available_at"] else None
        if valid.utcoffset() is None or valid.astimezone(UTC).date() != day or ready != retained:
            raise ValueError("Cached SIC source timestamps disagree with the release audit.")
        sources.append(SourceTime(valid, ready, "observation"))
    expected = pd.to_datetime([item.available_at for item in sources], utc=True).tz_localize(None).as_unit("ns")
    actual = pd.DatetimeIndex(data.available_at.values).as_unit("ns")
    if not actual.equals(expected):
        raise ValueError("Cached SIC availability timestamps disagree with the release audit.")
    return days, inputs, sources


def replay_cached(archive: Path, output: Path) -> dict:
    """Reproduce cutoff selection and SIC forecast verification without downloading inputs."""
    manifest = json.loads((archive / "nrt_source_manifest.json").read_text())
    cube = archive / manifest["cube"]["name"]
    if sha256(cube) != manifest["cube"]["sha256"]:
        raise ValueError("Cached SIC cube differs from the retained source manifest.")
    with xr.open_dataset(cube, engine="h5netcdf") as data:
        days, inputs, sources = cached_vintages(data, manifest)
        output.mkdir(parents=True, exist_ok=True)
        return report_for(data.sic.values, days, sources, inputs, output)


def run(raw: Path, target: Path) -> dict:
    region = config("region")
    days = [t.date() for t in pd.date_range(region["nrt_start"], region["nrt_end"])]
    raw.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)

    def download(day: date) -> dict:
        name = f"sic_pss25_{day:%Y%m%d}_am2_icdr_v04r00.nc"
        return fetch(f"{NRT}south/daily/{day.year}/{name}", raw / name, "NSIDC G10016 NRT SIC", "v04r00")

    with ThreadPoolExecutor(max_workers=8) as pool:
        records = list(pool.map(download, days))
    west, south, east, north = region["historical_bounds_m"]
    x = np.arange(west, east + 1, region["step_m"])
    y = np.arange(south, north + 1, region["step_m"])
    mask_record = fetch(f"{NSIDC}ancillary/{MASK_NAME}", raw / MASK_NAME, "NSIDC surface type", "v06r00")
    source_times: list[SourceTime] = []
    images = []
    selection = None
    for day, record in zip(days, records, strict=True):
        path = raw / record["filename"]
        array, _, _, created, selection = sic_arrays(path, x, y, day)
        with xr.open_dataset(path, engine="h5netcdf") as dataset:
            end = dataset.attrs["time_coverage_end"]
        available = release_time(created, end, record["http_last_modified"])
        source_times.append(SourceTime(datetime.fromisoformat(end), available, "observation"))
        record.update(observation_date=day.isoformat(), built_at=created, coverage_end=end,
                      used_available_at=available.isoformat() if available is not None else None)
        images.append(array)
    if selection is None:
        raise ValueError("No near-real-time data were received.")
    with xr.open_dataset(raw / MASK_NAME, engine="h5netcdf", mask_and_scale=False) as mask:
        water = mask.surface_type.values[selection] == 50
    values = np.where(water, np.asarray(images), np.nan).astype(np.float32)
    cube_file = target / "nrt_sic_cube.nc"
    cube = xr.Dataset(
        {"sic": (("time", "y", "x"), values, {"units": "1"}),
         "land": (("y", "x"), (~water).astype("u1")),
         "available_at": ("time", pd.DatetimeIndex([r.available_at for r in source_times]).tz_localize(None))},
        coords={"time": pd.DatetimeIndex(days), "x": x, "y": y},
        attrs={"mode": Mode.REALISTIC.value, "crs": "EPSG:3031", "source": "NOAA/NSIDC G10016 v4"},
    )
    cube.to_netcdf(cube_file, engine="h5netcdf", encoding={"sic": {"compression": "gzip", "compression_opts": 4}})
    report = report_for(values, days, source_times, records, target)
    report["source_manifest"] = "nrt_source_manifest.json"
    write_json(target / report["source_manifest"], {
        "mode": Mode.REALISTIC.value, "source": "NOAA/NSIDC G10016 v4 retained near-real-time vintages",
        "products": [*records, mask_record], "cube": {"name": cube_file.name, "sha256": sha256(cube_file)},
    })
    write_json(target / "nrt_sic_metrics.json", report)
    return report
