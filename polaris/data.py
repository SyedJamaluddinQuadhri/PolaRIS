"""Source manifests, issue-time selection and Antarctic archive adapters."""

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
NSIDC = "https://noaadata.apps.nsidc.org/NOAA/G02202_V6/"
BYU = "https://www.scp.byu.edu/data/iceberg/consolidated_database_v8.0.zip"


class Mode(StrEnum):
    REALISTIC = "issue-time-realistic"
    PRESCRIBED = "prescribed-forcing"
    ARCHIVAL = "archival-observation-date"
    SYNTHETIC = "synthetic-fixture"


@dataclass(frozen=True)
class SourceTime:
    valid_at: datetime
    available_at: datetime | None
    kind: str


def eligible(record: SourceTime, issue: datetime, mode: Mode) -> bool:
    """An ordinary observation must both exist and be published at issue time."""
    times = [record.valid_at, issue]
    if record.available_at is not None:
        times.append(record.available_at)
    if any(value.utcoffset() is None for value in times):
        raise ValueError("Source timestamps must include a UTC offset.")
    if record.kind not in {"observation", "forecast", "reanalysis", "static"}:
        raise ValueError(f"Unsupported source kind: {record.kind}")
    if mode == Mode.PRESCRIBED and record.kind == "reanalysis":
        return True
    if record.kind != "forecast" and record.valid_at > issue:
        return False
    if mode == Mode.ARCHIVAL and record.kind == "observation":
        return True
    return record.available_at is not None and record.available_at <= issue


def chronological_splits(days: list[date], max_lead_days: int = 7) -> dict[str, dict]:
    if max_lead_days < 0 or days != sorted(set(days)) or len(days) < 20:
        raise ValueError("A chronological series of at least 20 distinct days is required.")
    if any((b - a).days != 1 for a, b in zip(days, days[1:])):
        raise ValueError("Daily split manifest requires a continuous calendar.")
    boundaries = (0, len(days) // 2, 3 * len(days) // 4, len(days))
    output = {}
    for name, start, stop in zip(("train", "validation", "test"), boundaries, boundaries[1:]):
        block = days[start:stop]
        if len(block) <= max_lead_days:
            raise ValueError(f"Split {name} is too short for the target embargo.")
        output[name] = {
            "start": block[0].isoformat(),
            "target_end": block[-1].isoformat(),
            "issue_dates": [d.isoformat() for d in block if d + timedelta(days=max_lead_days) <= block[-1]],
        }
    return output


def config(name: str):
    return json.loads((ROOT / "configs" / f"{name}.json").read_text())


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def fetch(url: str, path: Path, product: str, version: str) -> dict:
    sidecar = path.with_suffix(path.suffix + ".json")
    if path.is_file() and sidecar.is_file():
        record = json.loads(sidecar.read_text())
        if record["url"] == url and record["sha256"] == sha256(path):
            return record
    temporary = path.with_suffix(path.suffix + ".part")
    with urlopen(Request(url, headers={"User-Agent": "PolaRIS research/0.1"}), timeout=30) as response:
        data = response.read(20_000_001)
        if len(data) > 20_000_000:
            raise ValueError(f"Source exceeds download limit: {url}")
        record = {
            "product": product, "version": version, "url": url,
            "retrieved_at": datetime.now(UTC).isoformat(), "http_last_modified": response.headers.get("Last-Modified"),
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "filename": path.name,
        }
    temporary.write_bytes(data)
    temporary.replace(path)
    write_json(sidecar, record)
    return record


def crop_indices(values: np.ndarray, grid: np.ndarray) -> np.ndarray:
    indices = np.abs(grid[:, None] - values[None, :]).argmin(axis=1)
    if np.max(np.abs(values[indices] - grid)) > 12_500:
        raise ValueError("Target grid extends beyond source support.")
    return indices


def sic_arrays(path: Path, xs: np.ndarray, ys: np.ndarray, day: date) -> tuple:
    with xr.open_dataset(path, engine="h5netcdf", mask_and_scale=False) as ds:
        if ds.attrs["geospatial_bounds_crs"] != "EPSG:3412" or ds.x.attrs["units"] != "meters":
            raise ValueError(f"Unexpected SIC grid in {path}")
        if pd.Timestamp(ds.time.values[0]).date() != day:
            raise ValueError(f"SIC date mismatch in {path}")
        raw = ds.cdr_seaice_conc
        if raw.attrs["units"] != "1" or raw.attrs["scale_factor"] != .01:
            raise ValueError("Unexpected SIC units or scale.")
        origin_x, origin_y = Transformer.from_crs(3031, 3412, always_xy=True).transform(*np.meshgrid(xs, ys))
        xi = crop_indices(ds.x.values, origin_x.ravel())
        yi = crop_indices(ds.y.values, origin_y.ravel())
        selection = (yi.reshape(origin_x.shape), xi.reshape(origin_y.shape))
        sic = raw.values[0][selection]
        flags = ds.cdr_seaice_conc_qa_flag.values[0][selection]
        temporal = ds.cdr_seaice_conc_interp_temporal_flag.values[0][selection]
        unavailable = (sic > 100) | (flags == 255) | ((flags & (8 | 32 | 64)) != 0) | (temporal != 0)
        return np.where(unavailable, np.nan, sic * .01), flags, temporal, ds.attrs["date_created"], selection


def sensor_tracks(path: Path, days: list[date], bounds: list[int], sensor: str) -> pd.DataFrame:
    labels = {
        "nic": "USNIC original-report flags in BYU consolidated archive v8.0",
        "ascat": "BYU original ASCAT-series observation flags in consolidated archive v8.0",
    }
    source_label = labels[sensor]
    lat_col, lon_col, flag_col = (f"{sensor}_{ordinal}" for ordinal in (1, 2, 3))
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    rows = []
    with ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith(".csv"):
                continue
            iceberg = Path(name).stem.upper()
            if not re.fullmatch(r"[A-D][0-9]{2}[A-Z]*", iceberg):
                continue
            with archive.open(name) as source:
                frame = pd.read_csv(source)
            if not {lat_col, lon_col, flag_col}.issubset(frame.columns):
                continue
            for record in frame.to_dict("records"):
                if record[flag_col] != 1:
                    continue
                day = datetime.strptime(str(int(record["date"])), "%Y%j").date()
                lat, lon = record[lat_col], record[lon_col]
                if not days[0] <= day <= days[-1] or not (-90 <= lat < -45 and -180 <= lon <= 180):
                    continue
                x, y = project.transform(lon, lat)
                if bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                    rows.append((iceberg, day.isoformat(), lon, lat, x, y, record.get("size_1"), record.get("size_2")))

    frame = pd.DataFrame(rows, columns=("iceberg_id", "observation_date", "lon", "lat", "x_m", "y_m",
                                        "archive_size_1", "archive_size_2"))
    frame = frame.drop_duplicates().sort_values(["iceberg_id", "observation_date"])
    conflicts = frame.duplicated(["iceberg_id", "observation_date"], keep=False)
    frame = frame.loc[~conflicts].copy()
    frame["available_at"] = pd.NaT
    frame["source"] = source_label
    frame["observation_quality"] = "archival_report_publication_unknown"
    for _, track in frame.groupby("iceberg_id"):
        gaps = pd.to_datetime(track.observation_date).diff().dt.total_seconds()
        speed = np.hypot(track.x_m.diff(), track.y_m.diff()) / gaps
        frame.loc[track.index[speed > 1.25], "observation_quality"] = "implausible_jump"
    return frame


def nic_tracks(path: Path, days: list[date], bounds: list[int]) -> pd.DataFrame:
    return sensor_tracks(path, days, bounds, "nic")


def build_archive(raw_dir: Path, target: Path) -> dict:
    region = config("region")
    days = [t.date() for t in pd.date_range(region["historical_start"], region["historical_end"])]
    bounds = region["historical_bounds_m"]
    step = region["step_m"]
    xs = np.arange(bounds[0], bounds[2] + 1, step)
    ys = np.arange(bounds[1], bounds[3] + 1, step)
    raw_dir.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    paths = [raw_dir / f"sic_pss25_{day:%Y%m%d}_F17_v06r00.nc" for day in days]

    def download(pair: tuple[date, Path]) -> dict:
        day, path = pair
        return fetch(f"{NSIDC}south/daily/{day.year}/{path.name}", path, "NSIDC G02202 SIC", "v06r00")

    with ThreadPoolExecutor(max_workers=8) as pool:
        records = list(pool.map(download, zip(days, paths)))

    mask_name = "G02202-ancillary-pss25-v06r00.nc"
    mask_path, track_path = raw_dir / mask_name, raw_dir / "byu-icebergs-v8.zip"
    records.append(fetch(f"{NSIDC}ancillary/{mask_name}", mask_path, "NSIDC surface type", "v06r00"))
    records.append(fetch(BYU, track_path, "BYU consolidated iceberg reports, USNIC subset", "v8.0"))
    sic, flags, temporal, publication, selection = [], [], [], [], None
    for path, day, record in zip(paths, days, records):
        array, qa, interp, created, selection = sic_arrays(path, xs, ys, day)
        sic.append(array)
        flags.append(qa)
        temporal.append(interp)
        publication.append(pd.Timestamp(created).tz_localize(None).to_datetime64())
        record.update(valid_date=day.isoformat(), created_at=created, units="1", source_crs="EPSG:3412")
    if selection is None:
        raise ValueError("Empty SIC archive.")
    with xr.open_dataset(mask_path, engine="h5netcdf", mask_and_scale=False) as ancillary:
        surface = ancillary.surface_type.values[selection]
        if not set(np.unique(surface)).issubset({50, 75, 200, 250}):
            raise ValueError("Unexpected surface type code.")
    land = surface != 50
    feature_names = ["sic", "wind_east", "wind_north", "current_east", "current_north"]
    values = np.full((len(days), len(ys), len(xs), len(feature_names)), np.nan, dtype=np.float32)
    values[..., 0] = np.where(land[None], np.nan, np.asarray(sic))
    longitudes, latitudes = Transformer.from_crs(3031, 4326, always_xy=True).transform(*np.meshgrid(xs, ys))
    dims = ("time", "y", "x", "feature")
    cube = xr.Dataset({
        "feature_cube": (dims, values),
        "missing_mask": (dims, (~np.isfinite(values)).astype("u1")),
        "land": (("y", "x"), land.astype("u1")),
        "surface_type": (("y", "x"), surface.astype("u1")),
        "sic_qa": (("time", "y", "x"), np.asarray(flags)),
        "sic_temporal_interpolation": (("time", "y", "x"), np.asarray(temporal)),
        "sic_product_created_at": ("time", np.asarray(publication)),
        "longitude": (("y", "x"), longitudes),
        "latitude": (("y", "x"), latitudes),
    }, coords={"time": pd.DatetimeIndex(days), "y": ys, "x": xs, "feature": feature_names,
               "feature_units": ("feature", ["1", "m/s", "m/s", "m/s", "m/s"])},
        attrs={"crs": "EPSG:3031", "mode": Mode.ARCHIVAL.value,
               "regrid": "nearest source cell, tolerance 12.5 km per projected axis",
               "reporting_time": "time coordinate labels UTC observation days, not issue availability",
               "forcing": "not retrieved"})
    cube.x.attrs["units"] = cube.y.attrs["units"] = "m"
    cube.to_netcdf(target / "feature_cube.nc", engine="h5netcdf",
                   encoding={"feature_cube": {"compression": "gzip", "compression_opts": 4}})
    tracks = nic_tracks(track_path, days, bounds)
    tracks.to_csv(target / "iceberg_tracks.csv", index=False)
    splits = chronological_splits(days)
    write_json(target / "split_manifest.json", splits)
    write_json(target / "replay_index.json", {
        "mode": Mode.ARCHIVAL.value, "issue_convention": "end of UTC observation date",
        "realistic_issues": [],
        "archival_issues": [{"date": d, "split": k} for k, v in splits.items() for d in v["issue_dates"]],
    })
    records[-2].update(units="categorical", source_crs="EPSG:3412")
    records[-1].update(units={"coordinates": "degrees", "size_fields": "nautical miles; retained as raw archive values"},
                       source_crs="EPSG:4326", historical_publication_times="unavailable")
    summary = {
        "mode": Mode.ARCHIVAL.value, "sic_days": len(days), "shape": list(values.shape),
        "track_rows": len(tracks), "icebergs": sorted(tracks.iceberg_id.unique().tolist()),
        "variables": feature_names, "crs": "EPSG:3031", "region": region["id"],
        "missing_sources": {
            "ERA5": "Build the separate prescribed-forcing product to populate these reserved slots.",
            "GLORYS12V1": "Build the separate prescribed-forcing product to populate these reserved slots.",
        },
        "products": {name: sha256(target / name) for name in (
            "feature_cube.nc", "iceberg_tracks.csv", "split_manifest.json", "replay_index.json")},
        "sources": records,
    }
    write_json(target / "source_manifest.json", summary)
    return summary


def load_forcing(path: Path, issue: datetime, mode: Mode) -> xr.Dataset:
    """Validate the canonical NetCDF interface for an explicitly acquired forcing subset."""
    with xr.open_dataset(path) as ds:
        if ds.attrs.get("crs") != "EPSG:3031" or "available_at" not in ds.coords:
            raise ValueError("Forcing must include EPSG:3031 coordinates and per-time available_at.")
        kind = ds.attrs.get("source_kind")
        if kind not in {"reanalysis", "forecast"}:
            raise ValueError("Forcing source_kind must be reanalysis or forecast.")
        expected = ("wind_east", "wind_north", "current_east", "current_north")
        for name in expected:
            if name not in ds or ds[name].dims != ("time", "y", "x") or ds[name].attrs.get("units") != "m/s":
                raise ValueError(f"Invalid canonical forcing field: {name}")
        times = pd.DatetimeIndex(ds.time.values, tz="UTC")
        if not times.is_monotonic_increasing or times.has_duplicates or times.hasnans:
            raise ValueError("Forcing validity timestamps must be distinct and ordered.")
        available = pd.DatetimeIndex(ds.available_at.values, tz="UTC")
        selected = [
            i for i, (t, a) in enumerate(zip(times, available, strict=True))
            if eligible(SourceTime(t.to_pydatetime(), None if pd.isna(a) else a.to_pydatetime(), kind), issue, mode)
        ]
        return ds.isel(time=selected).load()
