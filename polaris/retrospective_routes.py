"""A limited SIC-only route replay with archived NOAA/NSIDC issue cutoffs."""

import json
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from math import ceil
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd
import xarray as xr
from scipy.ndimage import label

from polaris.data import Mode, SourceTime, chronological_splits, config, sha256, write_json
from polaris.forecast import persistence
from polaris.hazard import VESSELS, HazardField, field, valid_sic
from polaris.issued_sic import cached_vintages, choose_record
from polaris.quality import FRESHNESS, freshness_reason
from polaris.routing import SCALES, STEP_H, Cell, Q, Route, RouteGraph, RouteMode, objective_weights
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
        sic_age_h=np.full(concentration.shape, elapsed), iceberg_age_h=None, calibration="deterministic",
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
            valid_day = pd.Timestamp(route.depart + timedelta(hours=hours_from_departure))
            valid_day = valid_day.tz_convert("UTC").tz_localize(None).normalize()
            index = dates.get(valid_day)
            samples[y, x, t] = values[index, y, x] if index is not None else np.nan
        concentrations = np.asarray(list(samples.values()))
        if not valid_sic(concentrations).all():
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
    allowed = (valid_sic(sic) & ~cube.land.values.astype(bool) & (sic < VESSELS["ice-capable"].ice_limit)).mean(axis=0)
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


def validate_issue_index(index: pd.DataFrame, days: list[date], inputs: list[dict],
                         sources: list[SourceTime]) -> None:
    """Verify the frozen split and the latest admissible input for every archived issue."""
    schedule = [
        (split, datetime.fromisoformat(day).replace(tzinfo=UTC))
        for split, window in chronological_splits(days).items()
        for day in window["issue_dates"]
    ]
    rows = index.to_dict("records")
    if [(row["split"], datetime.fromisoformat(row["issued_at"])) for row in rows] != schedule:
        raise ValueError("Route issue index disagrees with the frozen chronological split.")
    for row, (_, issue) in zip(rows, schedule, strict=True):
        selected = choose_record(sources, issue)
        fields = ("input_observation_day", "input_available_at", "input_sha256")
        actual = [None if pd.isna(row[key]) else row[key] for key in fields]
        expected: list[str | None] = [None, None, None]
        if selected is not None:
            available = sources[selected].available_at
            assert available is not None
            expected = [days[selected].isoformat(), available.isoformat(), inputs[selected]["sha256"]]
        if actual != expected:
            raise ValueError(f"Route issue index does not use the latest eligible SIC vintage at {issue.isoformat()}.")


def release_aligned_offset(index: pd.DataFrame, sources: list[SourceTime]) -> tuple[timedelta, int]:
    """Fit one UTC issue hour using release times known inside the training window."""
    train = [datetime.fromisoformat(item) for item in index[index["split"] == "train"].issued_at]
    start, end = min(train), max(train)
    seconds = [
        (ready - ready.replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds()
        for item in sources if (ready := item.available_at) is not None and start <= ready <= end
    ]
    if not seconds:
        raise ValueError("No verified training releases are available to fit the alternate schedule.")
    offset = timedelta(hours=ceil(median(seconds) / (STEP_H * 3600)) * STEP_H)
    if not timedelta(0) < offset < timedelta(days=1):
        raise ValueError("Training release schedule does not support a distinct within-day issue time.")
    return offset, len(seconds)


def endpoint_checks(graph: RouteGraph, at: Cell) -> dict:
    grid = graph.grid
    y, x = at
    if not (0 <= y < graph.rows and 0 <= x < graph.columns):
        return {"cell": at, "eligible": False, "failure_codes": ["ENDPOINT_OUTSIDE_GRID"]}
    masked = bool(grid.blocked_land[at])
    missing = bool(not grid.complete[(0, *at)] or grid.scenario.missing[at])
    ice_limit = bool(grid.blocked_ice[(0, *at)])
    freshness = freshness_reason("sic", float(grid.scenario.sic_age_h[at]))
    codes = []
    if masked:
        codes.append("GEOGRAPHIC_MASK")
    elif missing:
        codes.append("MISSING_SIC")
    if ice_limit:
        codes.append("VESSEL_ICE_LIMIT")
    if freshness in ("SIC_OBSERVATION_TOO_OLD", "SIC_OBSERVATION_UNAVAILABLE"):
        codes.append(freshness)
    observed = grid.mean_sic[(0, *at)]
    return {
        "cell": at, "x_m": float(graph.x_m[x]), "y_m": float(graph.y_m[y]),
        "eligible": graph.valid(at, 0), "land": masked, "missing_sic": missing, "sic_limit": ice_limit,
        "observed_sic": float(observed) if np.isfinite(observed) else None,
        "reason_codes": grid.evidence(y, x, 0)["reason_codes"], "failure_codes": codes,
    }


def connectivity_layers(graph: RouteGraph) -> dict[str, np.ndarray]:
    """Label the static spatial layers for SIC persistence at issue time.

    Corner-safe diagonals require both orthogonal cells, so four-neighbor
    components give the same spatial reachability as the route graph.
    """
    grid = graph.grid
    water = ~grid.blocked_land
    covered = water & grid.complete[0] & ~grid.scenario.missing
    within_limit = covered & ~grid.blocked_ice[0]
    return {
        key: label(mask)[0] for key, mask in (
            ("geography", water), ("sic_coverage", covered),
            ("vessel_ice_limit", within_limit), ("strict_evidence", within_limit & ~graph.unassessed),
        )
    }


def corridor_connectivity(layers: dict[str, np.ndarray], start: Cell, goal: Cell) -> dict[str, bool | None]:
    result: dict[str, bool | None] = {}
    for name, groups in layers.items():
        if any(not (0 <= y < groups.shape[0] and 0 <= x < groups.shape[1]) for y, x in (start, goal)):
            result[name] = None
        else:
            a, b = groups[start], groups[goal]
            result[name] = bool(a == b) if a and b else None
    return result


def search_failure(topology: dict[str, bool | None]) -> list[str]:
    for layer, code in (
        ("geography", "GEOGRAPHIC_DISCONNECTION"), ("sic_coverage", "SIC_COVERAGE_DISCONNECTION"),
        ("vessel_ice_limit", "VESSEL_LIMIT_DISCONNECTION"), ("strict_evidence", "EVIDENCE_DISCONNECTION"),
    ):
        if topology[layer] is False:
            return [code, "GRAPH_DISCONNECTION"]
    return ["NO_TIMED_PATH_WITHIN_HORIZON"]


def score_routes(archive: Path, output: Path, *, release_aligned: bool = False) -> dict:
    if output.resolve() == archive.resolve():
        raise ValueError("Historical route reports require a separate output directory.")
    region = config("region")
    cube_file = archive / "nrt_sic_cube.nc"
    index_file = archive / "nrt_issue_index.csv"
    source_file = archive / "nrt_source_manifest.json"
    manifest = json.loads(source_file.read_text())
    if sha256(cube_file) != manifest["cube"]["sha256"]:
        raise ValueError("The historical SIC cube digest differs from the retained source manifest.")
    with xr.open_dataset(cube_file, engine="h5netcdf") as source:
        days, inputs, sources = cached_vintages(source, manifest)
        cube = source.load()
    index = pd.read_csv(index_file)
    validate_issue_index(index, days, inputs, sources)
    test = index[index["split"] == "test"]
    offset, training_releases = release_aligned_offset(index, sources) if release_aligned else (timedelta(0), 0)
    corridors = dict(region["nrt_route_corridors"])
    control = training_corridor(cube, index)
    if control is not None:
        corridors["training-selected-control"] = control

    rows, issues = [], []
    for original_issue in test.issued_at:
        issue = datetime.fromisoformat(original_issue) + offset
        selected = choose_record(sources, issue)
        vintage = None
        graph = None
        layers = {}
        if selected is not None:
            observation, product = sources[selected], inputs[selected]
            assert observation.available_at is not None
            vintage = {
                "input_observation_day": days[selected].isoformat(),
                "input_valid_at": observation.valid_at.isoformat(),
                "input_available_at": observation.available_at.isoformat(),
                "input_sha256": product["sha256"],
                "input_age_hours": (issue - observation.valid_at).total_seconds() / 3600,
                "source_release_lag_hours": (observation.available_at - observation.valid_at).total_seconds() / 3600,
            }
            graph = RouteGraph(sic_only_grid(
                cube, pd.Timestamp(days[selected]), observation.valid_at, issue, product["sha256"]
            ))
            layers = connectivity_layers(graph)
        issues.append({"issued_at": issue.isoformat(), "vintage": vintage})
        for name, endpoints in corridors.items():
            start = (endpoints["start"][0], endpoints["start"][1])
            goal = (endpoints["goal"][0], endpoints["goal"][1])
            topology = corridor_connectivity(layers, start, goal)
            checks = [endpoint_checks(graph, at) for at in (start, goal)] if graph is not None else []
            for objective in OBJECTIVES:
                detail = {
                    "corridor": name, "objective": objective, "issued_at": issue.isoformat(),
                    "data_availability_cutoff": issue.isoformat(), "split": "test", "dataset_id": DATASET_ID,
                    "endpoint_checks": checks, "spatial_connectivity": topology,
                }
                if graph is None or vintage is None:
                    rows.append({**detail, "status": "no_eligible_sic_at_issue", "search_attempted": False,
                                 "primary_failure": "NO_ELIGIBLE_SIC_VINTAGE",
                                 "failure_codes": ["NO_ELIGIBLE_SIC_VINTAGE"]})
                    continue
                detail.update(vintage)
                if not all(item["eligible"] for item in checks):
                    codes = sorted({code for item in checks for code in item["failure_codes"]})
                    stale = "SIC_OBSERVATION_TOO_OLD"
                    blocking = [*codes, "BLOCKED_ENDPOINT"]
                    rows.append({**detail, "status": "endpoint_blocked_or_unassessed", "search_attempted": False,
                                 "primary_failure": stale if stale in codes else blocking[0],
                                 "failure_codes": blocking})
                    continue
                weights = objective_weights(objective, graph.grid.vessel.risk_preference) / SCALES
                # One deterministic member. Whole-path mean and CVaR are numerically identical.
                weights[3] += weights[4]
                route = graph.shortest(start, goal, issue, weights)
                if route is None:
                    codes = search_failure(topology)
                    rows.append({**detail, "status": "no_assessed_path_in_horizon", "search_attempted": True,
                                 "primary_failure": codes[0], "failure_codes": codes})
                    continue
                rows.append({**detail, "status": "planned_sic_only", "search_attempted": True,
                             "primary_failure": None, "failure_codes": [], "forecast": route.public(graph.grid, objective),
                             "realized": observe_path(route, cube, graph.grid.vessel.ice_limit)})
    output.mkdir(parents=True, exist_ok=True)
    route_file = output / "nrt_route_cases.json"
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
                "issued_with_available_sic": sum("input_sha256" in row for row in subset), "planned": len(planned), "verified_sic_exposure": len(valid),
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
        "evaluation_period": [issues[0]["issued_at"], issues[-1]["issued_at"]],
        "issue_schedule": {
            "name": "training-release-aligned" if release_aligned else "archived-midnight",
            "utc_hour": int(offset.total_seconds() / 3600),
            "training_release_count": training_releases,
            "rule": ("Median UTC clock of releases available within the training issue window, rounded up to the "
                     "first two-hour boundary at or after the median; fixed over the original held-out issue dates."
                     if release_aligned else "Original 00:00 UTC held-out issue timestamps."),
        },
        "issues": issues,
        "diagnostics": {
            "version": 1,
            "attempts": len(rows),
            "statuses": dict(sorted(Counter(row["status"] for row in rows).items())),
            "primary_failure_counts": dict(sorted(Counter(
                row["primary_failure"] for row in rows if row["primary_failure"]).items())),
            "overlapping_failure_counts": dict(sorted(Counter(
                code for row in rows for code in row["failure_codes"]).items())),
            "search_attempts": sum(row["search_attempted"] for row in rows),
            "routes_without_observed_verification": sum(
                row["realized"]["realized_sic_exposure_index_hours"] is None
                for row in rows if row["status"] == "planned_sic_only"),
            "spatial_connectivity_semantics": (
                "Layers add geographic masking, available SIC, vessel limit and strict evidence in order. "
                "Null means an endpoint is excluded at that layer."
            ),
        },
        "sic_age_exclusion_hours": FRESHNESS["sic"]["exclude_after_hours"],
        "corridors": corridors, "vessel": VESSELS["ice-capable"].model_dump(),
        "tail_level": Q, "summary": overview, "held_out_issues": len(test),
        "case_file": {"name": route_file.name, "sha256": sha256(route_file)},
        "inputs": {file.name: sha256(file) for file in (cube_file, index_file, source_file)},
        "limitations": [
            "The route exposure index only uses SIC. Icebergs, wind, current, and bathymetry were not assessed.",
            "Endpoints are fixed research grid cells. Vessel capabilities are illustrative.",
            "Exposure uses the original route schedule and archived daily SIC at touched cells. "
            "Later observations are isolated from route planning. Daily mean SIC can span time before departure.",
            "A deterministic member yields identical mean and CVaR. "
            "The experiment tests aging SIC and exposure trade-offs on real grids without joint hazard validation.",
        ],
    }
    write_json(output / "nrt_route_metrics.json", report)
    return report
