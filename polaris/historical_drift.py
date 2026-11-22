"""Prescribed-forcing hindcast against original BYU scatterometer fixes."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Geod, Transformer

from polaris.data import Mode, config, sensor_tracks, sha256, write_json
from polaris.forecast import constant_velocity, empirical_radius, rotate_to_grid

DAY_SECONDS = 86400
LEADS = (24, 48, 72)
VECTOR_FIELDS = ("wind_east", "wind_north", "current_east", "current_north")
MODELS = ("position_persistence", "constant_velocity", "current_only", "wind_current")
WINDAGE = .02
WGS84 = Geod(ellps="WGS84")
UNPROJECT = Transformer.from_crs(3031, 4326, always_xy=True)


class UnsupportedForcing(ValueError):
    """The projected point or valid date lacks forcing support."""


class Field:
    def __init__(self, dataset: xr.Dataset):
        if dataset.attrs.get("mode") != Mode.PRESCRIBED.value:
            raise ValueError("This hindcast requires an explicitly prescribed-forcing product.")
        self.x, self.y = dataset.x.values, dataset.y.values
        if (self.x.ndim != 1 or self.y.ndim != 1 or (np.diff(self.x) <= 0).any()
                or (np.diff(self.y) <= 0).any()):
            raise ValueError("Hindcast coordinates must be distinct increasing vectors.")
        self.days = pd.DatetimeIndex(dataset.time.values).normalize()
        if self.days.has_duplicates:
            raise ValueError("The daily forcing series must contain one timestamp per day.")
        if dataset.attrs.get("crs") != "EPSG:3031":
            raise ValueError("Drift expects winds and currents on EPSG:3031.")
        self.data = np.stack([dataset[name].values for name in VECTOR_FIELDS], axis=-1)
        self.indices = {time: i for i, time in enumerate(self.days)}

    def velocity(self, day: pd.Timestamp, point: np.ndarray, windage: float) -> np.ndarray:
        x, y = point
        if not (self.x[0] <= x <= self.x[-1] and self.y[0] <= y <= self.y[-1]):
            raise UnsupportedForcing("outside_projected_domain")
        index = self.indices.get(day)
        if index is None:
            raise UnsupportedForcing("missing_exact_forcing_date")
        col, row = int(np.abs(self.x - x).argmin()), int(np.abs(self.y - y).argmin())
        sample = self.data[index, row, col]
        if not np.isfinite(sample[2:]).all() or (windage and not np.isfinite(sample[:2]).all()):
            raise UnsupportedForcing("masked_reanalysis_cell")
        lon, lat = UNPROJECT.transform(x, y)
        vector = sample[2:] + windage * sample[:2] if windage else sample[2:]
        return rotate_to_grid(vector, lon, lat)

    def step(self, begin: np.ndarray, day: pd.Timestamp, windage: float) -> np.ndarray:
        end_day = day + pd.Timedelta(days=1)
        velocity = self.velocity(day, begin, windage)
        provisional = begin + velocity * DAY_SECONDS
        finish_velocity = self.velocity(end_day, provisional, windage)
        return begin + .5 * (velocity + finish_velocity) * DAY_SECONDS


def geodesic_error(estimate: np.ndarray, truth: np.ndarray) -> float:
    lon_a, lat_a = UNPROJECT.transform(*estimate)
    lon_b, lat_b = UNPROJECT.transform(*truth)
    return float(WGS84.inv(lon_a, lat_a, lon_b, lat_b)[2] / 1000)


def compute_cases(tracks: pd.DataFrame, grid: Field, splits: dict) -> tuple[pd.DataFrame, dict]:
    target_rows: list[dict] = []
    attrition: Counter[tuple[str, int, str]] = Counter()
    valid = tracks[tracks.observation_quality != "implausible_jump"]
    for iceberg, track in valid.groupby("iceberg_id"):
        dates = pd.DatetimeIndex(track.observation_date)
        locations = track[["x_m", "y_m"]].to_numpy()
        exact = {date: i for i, date in enumerate(dates)}
        for split in ("validation", "test"):
            issue_dates = {pd.Timestamp(day) for day in splits[split]["issue_dates"]}
            for index, origin in enumerate(dates):
                if origin not in issue_dates:
                    continue
                previous = dates[index - 1] if index else None
                step_h = (origin - previous).total_seconds() / 3600 if previous is not None else None
                position = locations[index]
                advected, drift = position.copy(), position.copy()
                failure = None
                for lead in LEADS:
                    start_day = origin + pd.Timedelta(hours=lead - 24)
                    if failure is None:
                        try:
                            advected = grid.step(advected, start_day, 0.)
                            drift = grid.step(drift, start_day, WINDAGE)
                        except UnsupportedForcing as error:
                            failure = str(error)
                    target_i = exact.get(origin + pd.Timedelta(hours=lead))
                    if target_i is None:
                        continue
                    attrition[split, lead, "matched_exact_target"] += 1
                    if step_h is None or step_h > 96:
                        attrition[split, lead, "insufficient_recent_previous_fix"] += 1
                        continue
                    if failure:
                        attrition[split, lead, failure] += 1
                        continue
                    prediction = constant_velocity(locations[index - 1:index + 1],
                                                   np.array([-step_h, 0.]), np.array([lead]))[0]
                    truth = locations[target_i]
                    row = {"split": split, "iceberg_id": iceberg, "observation_day": origin.date().isoformat(),
                           "target_day": dates[target_i].date().isoformat(), "lead_hours": lead,
                           "previous_fix_gap_hours": step_h,
                           "actual_end_x_m": truth[0], "actual_end_y_m": truth[1],
                           "initial_x_m": position[0], "initial_y_m": position[1]}
                    for model, estimate in zip(MODELS, (position, prediction, advected, drift), strict=True):
                        row[f"{model}_end_x_m"] = estimate[0]
                        row[f"{model}_end_y_m"] = estimate[1]
                        row[f"{model}_error_km"] = geodesic_error(estimate, truth)
                    target_rows.append(row)
    audit = {split: {str(lead): {flag: n for (name, h, flag), n in sorted(attrition.items())
                                if name == split and h == lead} for lead in LEADS}
             for split in ("validation", "test")}
    return pd.DataFrame(target_rows), audit


def summarized(cases: pd.DataFrame) -> dict:
    outputs = {}
    for lead in LEADS:
        calibration = cases[(cases["split"] == "validation") & (cases["lead_hours"] == lead)]
        test = cases[(cases["split"] == "test") & (cases["lead_hours"] == lead)]
        by_model: dict[str, dict] = {}
        for model in MODELS:
            errors = test[f"{model}_error_km"].values
            reference = test["constant_velocity_error_km"].values
            fit = calibration[f"{model}_error_km"].values
            by_model[model] = {
                "fde_km": float(errors.mean()) if errors.size else None,
                "median_error_km": float(np.median(errors)) if errors.size else None,
                "paired_delta_vs_velocity_km": float((errors - reference).mean()) if errors.size else None,
                "calibration_n": len(fit),
                "regions": {},
            }
            for coverage in (.8, .95):
                radius = empirical_radius(fit, coverage) if fit.size else None
                achieved = float(np.mean(errors <= radius)) if radius is not None and errors.size else None
                by_model[model]["regions"][str(int(coverage * 100))] = {
                    "radius_km": radius,
                    "test_coverage": achieved,
                    "absolute_coverage_error": abs(achieved - coverage) if achieved is not None else None,
                }
        outputs[str(lead)] = {"n": len(test), "test_icebergs": sorted(test.iceberg_id.unique().tolist()),
                              "models": by_model}
    return outputs


def merge_prescribed_cube(archive_cube: Path, forcing: xr.Dataset, output: Path) -> None:
    with xr.open_dataset(archive_cube, engine="h5netcdf") as source:
        cube = source.load()
    for axis in ("x", "y"):
        if not np.array_equal(cube[axis].values, forcing[axis].values):
            raise ValueError(f"Archive and reanalysis {axis} grids differ.")
    nominal = pd.DatetimeIndex(forcing.time.values).normalize()
    if not np.array_equal(cube.time.values, nominal.values):
        raise ValueError("Source coverage must include the exact archive observation days.")
    features = cube.feature_cube.to_numpy()
    for feature in VECTOR_FIELDS:
        idx = list(cube.feature.values).index(feature)
        features[..., idx] = np.where(cube.land.values[None], np.nan, forcing[feature].values)
    cube["feature_cube"] = (cube.feature_cube.dims, features)
    cube["missing_mask"] = (cube.missing_mask.dims, (~np.isfinite(features)).astype("u1"))
    cube["forcing_valid_time"] = ("time", forcing.time.values)
    cube["forcing_available_at"] = ("time", forcing.available_at.values)
    cube.attrs.update(mode=Mode.PRESCRIBED.value, forcing=forcing.attrs["data_lineage"],
                      alignment="Daily ERA5 hour and GLORYS daily mean share native valid time.")
    cube.to_netcdf(output, engine="h5netcdf",
                   encoding={"feature_cube": {"compression": "gzip", "compression_opts": 4}})


def benchmark(tracks: pd.DataFrame, grid: Field, splits: dict) -> tuple[dict, pd.DataFrame]:
    cases, attrition = compute_cases(tracks, grid, splits)
    if cases.empty:
        raise ValueError("No paired archive cases survive observation and forcing QA.")
    test_episodes = cases[cases["split"] == "test"].groupby(["iceberg_id", "observation_day"]).filter(
        lambda group: len(group) == len(LEADS))
    region = config("region")
    report = {
        "mode": Mode.PRESCRIBED.value,
        "period": [region["historical_start"], region["historical_end"]],
        "tracks_source": "BYU consolidated v8.0 ASCAT/OSCAT-2 original observation flags only",
        "observation_rows": len(tracks), "named_icebergs": sorted(tracks.iceberg_id.unique().tolist()),
        "forecast_coordinate_convention": "EPSG:3031 integrated positions. WGS84 geodesic error in km.",
        "physics": {"method": "daily predictor/corrector projected current and optional windage",
                    "windage": WINDAGE, "forced_by": ["ERA5 10 m wind", "GLORYS12V1 near-surface daily currents"]},
        "matched_iceberg_by_lead_hours": summarized(cases),
        "complete_test_episodes": int(len(test_episodes) // len(LEADS)),
        "complete_episode_ade_km": {
            model: float(test_episodes[f"{model}_error_km"].mean()) if not test_episodes.empty else None
            for model in MODELS
        },
        "attrition": attrition,
        "limitations": [
            "Original within-day observation and publication times are unknown. Leads are date-matched.",
            "Later reanalysis forcing is supplied explicitly. The results are prescribed hindcast scores.",
            "The same small subset of named icebergs contributes correlated cases. Coverage is descriptive.",
            "No independent navigation outcomes, operational issue-time validation or route safety certification.",
        ],
    }
    return report, cases


def replay_cached(archive: Path, output: Path) -> dict:
    splits = json.loads((archive / "split_manifest.json").read_text())
    tracks = pd.read_csv(archive / "scatterometer_tracks.csv")
    with xr.open_dataset(archive / "prescribed_forcing.nc", engine="h5netcdf") as forcing:
        report, cases = benchmark(tracks, Field(forcing), splits)
    output.mkdir(parents=True, exist_ok=True)
    cases.to_csv(output / "prescribed_iceberg_cases.csv", index=False)
    return report


def run(archive: Path, source_tracks: Path) -> dict:
    region = config("region")
    days = [t.date() for t in pd.date_range(region["historical_start"], region["historical_end"])]
    splits = json.loads((archive / "split_manifest.json").read_text())
    tracks = sensor_tracks(source_tracks, days, region["historical_bounds_m"], "ascat")
    tracks_file = archive / "scatterometer_tracks.csv"
    tracks.to_csv(tracks_file, index=False)
    paths_file = archive / "prescribed_iceberg_cases.csv"
    feature_file = archive / "prescribed_feature_cube.nc"
    forcing_path = archive / "prescribed_forcing.nc"
    with xr.open_dataset(forcing_path, engine="h5netcdf") as forcing:
        report, cases = benchmark(tracks, Field(forcing), splits)
        merge_prescribed_cube(archive / "feature_cube.nc", forcing, feature_file)
    cases.to_csv(paths_file, index=False)
    report["input_digests"] = {name: sha256(path) for name, path in (
        ("byu_consolidated_archive", source_tracks), ("forcing", forcing_path),
        ("archival_feature_cube", archive / "feature_cube.nc"),
    )}
    report["output_digests"] = {path.name: sha256(path) for path in (tracks_file, paths_file, feature_file)}
    write_json(archive / "prescribed_iceberg_metrics.json", report)
    return report
