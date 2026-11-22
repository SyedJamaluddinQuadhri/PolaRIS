"""A limited SIC-only route replay with archived NOAA/NSIDC issue cutoffs."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from polaris.data import Mode, config, sha256, write_json
from polaris.forecast import persistence
from polaris.hazard import VESSELS, HazardField, field
from polaris.quality import FRESHNESS
from polaris.routing import SCALES, Q, Route, RouteGraph, RouteMode, objective_weights
from polaris.scenarios import LEADS, ScenarioSet

OBJECTIVES: tuple[RouteMode, ...] = ("fast", "safer")
DATASET_ID = "noaa-nsidc-g10016-v4-retained-vintages"


def sic_only_grid(cube: xr.Dataset, observed_day: pd.Timestamp, observed_at: datetime,
                  issued: datetime, source_hash: str) -> HazardField:
    concentration = cube.sic.sel(time=observed_day).values
    elapsed = (issued - observed_at).total_seconds() / 3600
    member_id = f"nrt-sic-persistence-{source_hash[:12]}"
    field_shape = (1, len(LEADS), 2)
    scenario = ScenarioSet(
        id=f"{member_id}-{issued:%Y%m%d}", issue_time=issued, case="initial", method="deterministic",
        member_ids=(member_id,), sic=persistence(concentration, LEADS)[None],
        iceberg_m=np.full(field_shape, np.nan), wind_m_s=np.full(field_shape, np.nan),
        current_m_s=np.full(field_shape, np.nan),
        observed_sic=concentration, land=cube.land.values.astype(bool),
        restricted=np.zeros_like(concentration, dtype=bool), missing=~np.isfinite(concentration),
        sic_age_h=np.full_like(concentration, elapsed), iceberg_age_h=None, calibration="deterministic",
        x_m=cube.x.values, y_m=cube.y.values, provenance=Mode.REALISTIC, assess_icebergs=False,
        assess_wind=False, assess_current=False,
        dataset_id=DATASET_ID,
    )
    return field(scenario, VESSELS["ice-capable"])


def observe_path(route: Route, cube: xr.Dataset, ice_limit: float) -> dict:
    """Score the published path on its original schedule using later observed daily SIC."""
    dates = {pd.Timestamp(value): i for i, value in enumerate(cube.time.values)}
    values = cube.sic.values
    exposures = []
    ice_limit_exceeded = False
    unsupported = 0
    for a, b in zip(route.path, route.path[1:]):
        samples = {}
        for y, x, t in RouteGraph.edge_samples(a, b):
            hours_from_departure = int(LEADS[t] - LEADS[route.path[0][2]])
            valid_day = pd.Timestamp(route.depart + timedelta(hours=hours_from_departure)).tz_localize(None).normalize()
            index = dates.get(valid_day)
            samples[y, x, t] = values[index, y, x] if index is not None else np.nan
        concentrations = np.asarray(list(samples.values()))
        if not np.isfinite(concentrations).all():
            unsupported += 1
            continue
        ice_limit_exceeded |= bool(concentrations.max() >= ice_limit)
        exposures.append(sum(float(hours * (samples[state] / ice_limit) ** 2)
                             for state, hours in RouteGraph.exposure_samples(a, b)))
    return {"realized_sic_exposure_index_hours": sum(exposures) if not unsupported else None,
            "observed_sic_limit_reached": ice_limit_exceeded if not unsupported else None,
            "edges_with_missing_truth": unsupported}


def training_corridor(cube: xr.Dataset, issued: pd.DataFrame) -> dict | None:
    """Choose a 300–400 km north–south control using only training input vintages."""
    training = issued[(issued["split"] == "train") & issued.input_observation_day.notna()]
    if training.empty:
        return None
    dates = pd.to_datetime(training.input_observation_day).to_numpy()
    sic = cube.sic.sel(time=dates).values
    allowed = (np.isfinite(sic) & (sic < VESSELS["ice-capable"].ice_limit)).mean(axis=0)
    candidates = []
    for col in range(allowed.shape[1]):
        for low in range(allowed.shape[0] - 12):
            for length in range(12, min(17, allowed.shape[0] - low)):
                high = low + length
                column = allowed[low:high + 1, col]
                distance = float((cube.y.values[high] - cube.y.values[low]) / 1000)
                if column.min() >= .8 and 300 <= distance <= 400:
                    candidates.append((float(column.min()), float(column.mean()), distance, low, high, col))
    if not candidates:
        return None
    support, _, distance, low, high, col = max(candidates)
    return {"start": [low, col], "goal": [high, col], "training_minimum_open_fraction": support,
            "training_straight_line_distance_km": distance, "selection": "training SIC vintages only"}


def score_routes(archive: Path, output: Path | None = None) -> dict:
    region = config("region")
    cube_file = archive / "nrt_sic_cube.nc"
    index_file = archive / "nrt_issue_index.csv"
    source_file = archive / "nrt_source_manifest.json"
    manifest = json.loads(source_file.read_text())
    if sha256(cube_file) != manifest["cube"]["sha256"]:
        raise ValueError("The historical SIC cube digest differs from the retained source manifest.")
    sources = {item["observation_date"]: item for item in manifest["products"] if "observation_date" in item}
    with xr.open_dataset(cube_file, engine="h5netcdf") as source:
        cube = source.load()
    index = pd.read_csv(index_file)
    test = index[index["split"] == "test"]
    corridors = dict(region["nrt_route_corridors"])
    control = training_corridor(cube, index)
    if control is not None:
        corridors["training-selected-control"] = control
    rows = []
    for record in test.to_dict("records"):
        if pd.isna(record["input_observation_day"]):
            continue
        issue = datetime.fromisoformat(record["issued_at"])
        observed_day = pd.Timestamp(record["input_observation_day"])
        source = sources[record["input_observation_day"]]
        published = pd.Timestamp(cube.available_at.sel(time=observed_day).values).tz_localize("UTC")
        available = datetime.fromisoformat(record["input_available_at"])
        observed_at = datetime.fromisoformat(source["coverage_end"])
        if (pd.isna(published) or published != available or available > issue
                or observed_at > issue
                or source["sha256"] != record["input_sha256"]
                or not source["used_available_at"]
                or datetime.fromisoformat(source["used_available_at"]) != available):
            raise ValueError("Route input vintage disagrees with the checked issue cutoff.")
        grid = sic_only_grid(cube, observed_day, observed_at, issue, record["input_sha256"])
        graph = RouteGraph(grid)
        for name, endpoints in corridors.items():
            start = (endpoints["start"][0], endpoints["start"][1])
            goal = (endpoints["goal"][0], endpoints["goal"][1])
            for objective in OBJECTIVES:
                detail = {"corridor": name, "objective": objective, "issued_at": issue.isoformat(),
                          "data_availability_cutoff": issue.isoformat(), "split": "test",
                          "dataset_id": DATASET_ID,
                          "input_valid_at": observed_at.isoformat(),
                          "input_available_at": record["input_available_at"], "input_observation_day":
                              record["input_observation_day"], "input_sha256": record["input_sha256"]}
                if not graph.valid(start, 0) or not graph.valid(goal, 0):
                    endpoint_flags = [
                        {"cell": at, "land": bool(grid.blocked_land[at]),
                         "missing_sic": bool(grid.scenario.missing[at]),
                         "sic_limit": bool(grid.blocked_ice[(0, *at)]),
                         "reason_codes": grid.evidence(*at, 0)["reason_codes"]}
                        for at in (start, goal)
                    ]
                    rows.append({**detail, "status": "endpoint_blocked_or_unassessed",
                                 "endpoint_checks": endpoint_flags})
                    continue
                weights = objective_weights(objective, grid.vessel.risk_preference) / SCALES
                # One deterministic member. Whole-path mean and CVaR are numerically identical.
                weights[3] += weights[4]
                route = graph.shortest(start, goal, issue, weights)
                if route is None:
                    rows.append({**detail, "status": "no_assessed_path_in_horizon"})
                    continue
                rows.append({**detail, "status": "planned_sic_only", "forecast": route.public(grid, objective),
                             "realized": observe_path(route, cube, grid.vessel.ice_limit)})
    target = output if output is not None else archive
    target.mkdir(parents=True, exist_ok=True)
    route_file = target / "nrt_route_cases.json"
    write_json(route_file, rows)
    overview = {}
    for corridor in corridors:
        results: dict[str, dict] = {}
        checked: dict[RouteMode, dict[str, tuple[float, float]]] = {}
        for objective in OBJECTIVES:
            subset = [row for row in rows if row["corridor"] == corridor and row["objective"] == objective]
            planned = [row for row in subset if row["status"] == "planned_sic_only"]
            valid = [row for row in planned if row["realized"]["realized_sic_exposure_index_hours"] is not None]
            losses = [row["realized"]["realized_sic_exposure_index_hours"] for row in valid]
            checked[objective] = {
                row["issued_at"]: (row["realized"]["realized_sic_exposure_index_hours"], row["forecast"]["eta_hours"])
                for row in valid
            }
            results[objective] = {
                "issued_with_available_sic": len(subset), "planned": len(planned), "verified_sic_exposure": len(valid),
                "mean_realized_sic_exposure_index_hours": float(np.mean(losses)) if losses else None,
                "observed_ice_limit_cases": sum(row["realized"]["observed_sic_limit_reached"] for row in valid),
            }
        paired = sorted(set(checked["fast"]) & set(checked["safer"]))
        results["paired_exposure_first_minus_fast"] = {
            "n": len(paired),
            "mean_exposure_delta_index_hours": float(np.mean([
                checked["safer"][issue][0] - checked["fast"][issue][0] for issue in paired])) if paired else None,
            "mean_planned_eta_delta_hours": float(np.mean([
                checked["safer"][issue][1] - checked["fast"][issue][1] for issue in paired])) if paired else None,
        }
        overview[corridor] = results
    report = {
        "mode": Mode.REALISTIC.value, "scope": "sea-ice-only route benchmark",
        "dataset_id": DATASET_ID, "model_version": "0.2.0", "split": "test",
        "evaluation_period": [test.issued_at.min(), test.issued_at.max()],
        "sic_age_exclusion_hours": FRESHNESS["sic"]["exclude_after_hours"],
        "corridors": corridors, "vessel": VESSELS["ice-capable"].model_dump(),
        "tail_level": Q, "summary": overview, "held_out_issues": len(test),
        "case_file": {"name": route_file.name, "sha256": sha256(route_file)},
        "inputs": {file.name: sha256(file) for file in (cube_file, index_file, source_file)},
        "limitations": [
            "The route exposure index only uses SIC. Icebergs, wind, current, and bathymetry were not assessed.",
            "Endpoints are fixed research grid cells. Vessel capabilities are illustrative.",
            "Exposure uses the original route schedule and archived daily SIC at touched cells. "
            "Later observations are isolated from route planning.",
            "A deterministic member yields identical mean and CVaR. "
            "The experiment tests aging SIC and exposure trade-offs on real grids without joint hazard validation.",
        ],
    }
    write_json(target / "nrt_route_metrics.json", report)
    return report
