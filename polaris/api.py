"""FastAPI services for the frozen local PolaRIS demonstration."""

import gzip
import hashlib
import json
import logging
import os
from collections import OrderedDict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi import Path as PathParam
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from polaris.data import ROOT, config
from polaris.decision import Policy, evaluate
from polaris.hazard import (
    MIN_MEMBER_FRACTION,
    VESSELS,
    HazardField,
    VesselProfile,
    cached_field,
    field,
    member_mean,
    query,
    valid_sic,
)
from polaris.quality import Quality, missing_sic_observation
from polaris.routing import Route, RouteGraph, RouteMode, optimize, route_candidates, time_bin
from polaris.scenarios import (
    COLS,
    ISSUE,
    LEADS,
    REGION,
    ROWS,
    X_M,
    Y_M,
    Case,
    Pairing,
    ScenarioEvent,
    build,
)
from polaris.voi import score_candidates

VesselId = Literal["research", "ice-capable"]
Lead = Annotated[int, Field(ge=0, le=72, multiple_of=2)]
Row = Annotated[int, Field(ge=0, lt=ROWS)]
Column = Annotated[int, Field(ge=0, lt=COLS)]
Matrix = list[list[float | None]]
Position = tuple[float, float]


class ForecastRequest(BaseModel):
    case: Case = "initial"
    method: Pairing = "coupled"
    hour: Lead = 24
    include_members: bool = False


class ForecastMeta(BaseModel):
    issue_time: datetime
    valid_time: datetime
    source_cutoff: datetime
    lead_hours: int
    scenario_event: ScenarioEvent
    horizon_hours: int
    model_id: str
    model_version: str
    dataset_id: str
    region_id: str
    crs: str
    units: str
    scenario_set_id: str
    calibration: str
    run_mode: Literal["synthetic-fixture"] = "synthetic-fixture"


class SeaIceResponse(BaseModel):
    meta: ForecastMeta
    mean: Matrix
    interval_80_lower: Matrix
    interval_80_upper: Matrix
    members: dict[str, Matrix] | None = None


class IcebergResponse(BaseModel):
    meta: ForecastMeta
    iceberg_id: str
    scope: str
    tracks_m: dict[str, list[Position]]
    selected_positions_m: dict[str, Position]
    lead_hours: list[int]


class ScenarioSummary(BaseModel):
    scenario_set_id: str
    issue_time: datetime
    source_cutoff: datetime
    dataset_id: str
    model_version: str
    scenario_event: ScenarioEvent
    generation_method: Pairing
    member_ids: list[str]
    member_weights: dict[str, float]
    diagnostics: dict[str, float | None]
    provenance: Literal["synthetic-fixture"] = "synthetic-fixture"


class QualityState(BaseModel):
    status: Quality
    reason_codes: list[str]
    last_observed_at: datetime | None
    sic_age_hours: float | None
    iceberg_age_hours: float | None
    missing_fraction: float
    lead_hours: int
    row: int
    column: int
    score_version: str


class HazardQuery(BaseModel):
    case: Case = "initial"
    method: Pairing = "coupled"
    vessel: VesselId = "research"
    row: Row
    column: Column
    hour: Lead = 0
    scenario_set_id: str | None = None


class HazardResult(BaseModel):
    row: int
    column: int
    x_m: float
    y_m: float
    valid_time: datetime
    forecast_issue_time: datetime
    source_cutoff: datetime
    dataset_id: str
    model_version: str
    vessel_id: str
    scenario_set_id: str
    valid_member_count: int
    total_member_count: int
    event_definition: str
    event_frequency: float | None
    severity_by_member: dict[str, float] | None
    constraints: list[str]
    evidence: QualityState
    provenance: Literal["synthetic-fixture"]


class EnvironmentCell(BaseModel):
    row: int
    column: int
    observed_sic: float | None
    forecast_sic: float | None
    sic_spread: float | None
    hazard_frequency: float | None
    quality: Quality
    sic_age_hours: float | None
    land: bool
    restricted: bool


class EnvironmentResponse(BaseModel):
    meta: ForecastMeta
    cells: list[EnvironmentCell]
    x_m: list[float]
    y_m: list[float]
    start: tuple[int, int]
    goal: tuple[int, int]
    vessels: list[VesselProfile]


class OptimizeRequest(BaseModel):
    case: Case = "initial"
    method: Pairing = "coupled"
    vessel: VesselId = "research"
    start: tuple[Row, Column] = tuple(REGION["start"])
    goal: tuple[Row, Column] = tuple(REGION["goal"])
    departure_time: AwareDatetime | None = Field(
        default=None, description="Absolute vessel departure in ISO 8601 with a timezone offset."
    )
    departure_hour: Lead | None = Field(
        default=None, json_schema_extra={"deprecated": True},
        description="Legacy hours after the initial demonstration issue (2024-09-15T12:00:00Z).",
    )

    @field_validator("departure_time", mode="before")
    @classmethod
    def absolute_time_format(cls, value):
        if value is not None and not isinstance(value, datetime) and (
            not isinstance(value, str) or "T" not in value.upper()
        ):
            raise ValueError("Use an ISO 8601 departure timestamp with a timezone offset.")
        return value

    @model_validator(mode="after")
    def distinct_endpoints(self):
        if self.start == self.goal:
            raise ValueError("Origin and destination must be different.")
        if self.departure_time is not None and self.departure_hour is not None:
            raise ValueError("Supply one departure field.")
        return self

    def departure_at(self, grid: HazardField) -> datetime:
        if self.departure_time is None:
            hour = self.departure_hour if self.departure_hour is not None else 4
            departure = ISSUE + timedelta(hours=hour)
        else:
            departure = self.departure_time.astimezone(UTC)
        try:
            time_bin(grid, departure)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return departure


class TimedPoint(BaseModel):
    row: int
    column: int
    x_m: float
    y_m: float
    arrival_hours: int
    valid_time: datetime


class RouteDecision(BaseModel):
    route_id: str
    mode: RouteMode
    vessel_id: str
    scenario_set_id: str
    forecast_issue_time: datetime
    source_cutoff: datetime
    dataset_id: str
    model_version: str
    departs_at: datetime
    arrives_at: datetime
    path: list[TimedPoint]
    distance_km: float
    eta_hours: float
    fuel_index: float
    expected_exposure: float | None
    tail_exposure: float | None
    losses_by_member: dict[str, float] | None
    tail_level: float
    objective_score: float | None
    warnings: list[str]
    constraints_violated: list[str]
    provenance: Literal["synthetic-fixture"]


class OptimizeResponse(BaseModel):
    routes: dict[RouteMode, RouteDecision]
    case: Case
    method: Pairing
    provenance: Literal["synthetic-fixture"] = "synthetic-fixture"


class ReplanRequest(BaseModel):
    route_id: Annotated[str, Field(pattern="^[a-f0-9]{20}$")]
    case: Case = "update"
    policy: Policy = "hysteresis"


class RouteMetrics(BaseModel):
    expected_exposure: float
    tail_exposure: float
    eta_hours: float
    warnings: list[str]


class CounterfactualResult(BaseModel):
    held_component: str
    would_switch: bool
    same_selected_geometry: bool
    triggers: list[str]


class ReplanTrace(BaseModel):
    old_route_id: str
    new_route_id: str | None
    previous_scenario_set: str
    new_scenario_set: str
    previous_issue_time: datetime
    new_issue_time: datetime
    scenario_event: ScenarioEvent
    policy: Policy
    triggered: bool
    trigger_conditions: list[str]
    switched: bool
    decision: Literal["retain", "switch", "abstain"]
    reason: str
    before: RouteMetrics
    existing_under_update: RouteMetrics | None
    after: RouteMetrics | None
    candidate_under_update: RouteMetrics | None
    expected_delta: float | None
    tail_delta: float | None
    spread_delta: float | None
    previous_tail_spread: float
    switch_margin: float
    counterfactuals: list[CounterfactualResult]
    route: RouteDecision | None
    provenance: Literal["synthetic-fixture"]


class ObservationCandidate(BaseModel):
    id: str
    observation: str
    row: int | None
    column: int | None
    lead_hours: int
    simulated_cost: float
    prior_expected_loss: float
    posterior_expected_loss: float
    gross_voi: float
    net_voi: float
    spread: float
    split_median: float
    distinct_post_observation_actions: int
    feasible: bool
    recommended: bool


class ObservationValueResponse(BaseModel):
    scenario_set_id: str
    candidates: list[ObservationCandidate]
    provenance: Literal["experimental-synthetic-voi"] = "experimental-synthetic-voi"


class ModelResponse(BaseModel):
    id: str
    version: str
    provenance: str
    report: dict | None
    limitations: list[str]


@dataclass(frozen=True)
class StoredRoute:
    route: Route
    grid: HazardField
    mode: RouteMode


routes: OrderedDict[str, StoredRoute] = OrderedDict()
registry_lock = Lock()
logger = logging.getLogger("uvicorn.error")
app = FastAPI(title="PolaRIS Navigation Research API", version="0.1.0", docs_url=None, redoc_url=None,
              description="Synthetic route demonstration and retrospective forecast baselines for SIH26059.")


def meta(case: Case, method: Pairing, hour: int, model_id: str, units: str) -> ForecastMeta:
    scenario = build(case, method)
    return ForecastMeta(
        issue_time=scenario.issue_time, valid_time=scenario.issue_time + timedelta(hours=hour),
        source_cutoff=scenario.issue_time, lead_hours=hour, horizon_hours=int(LEADS[-1]),
        scenario_event=scenario.event,
        model_id=model_id, model_version=scenario.model_version, dataset_id=scenario.dataset_id,
        region_id=REGION["id"], crs=REGION["crs"],
        units=units, scenario_set_id=scenario.id, calibration=scenario.calibration,
    )


def matrix(values: np.ndarray, mask: np.ndarray) -> Matrix:
    return [[None if hidden else float(value) for value, hidden in zip(row, mask_row)]
            for row, mask_row in zip(values, mask | ~np.isfinite(values))]


def store(route: Route, grid: HazardField, mode: RouteMode) -> dict:
    key = hashlib.sha256(repr((grid.scenario.id, grid.vessel.id, mode, route.depart, route.path))
                         .encode()).hexdigest()[:20]
    with registry_lock:
        routes[key] = StoredRoute(route, grid, mode)
        routes.move_to_end(key)
        if len(routes) > 256:
            routes.popitem(last=False)
    return {"route_id": key, **route.public(grid, mode)}


def stored(route_id: str) -> StoredRoute:
    with registry_lock:
        item = routes.get(route_id)
    if item is None:
        raise HTTPException(404, "Route is absent from the current local session.")
    return item


@app.get("/health")
def health() -> dict[str, str | bool]:
    return {"status": "ok", "mode": "offline-synthetic-fixture", "source_bundle": bundle_path() is not None}


@app.post("/forecast/sea-ice", response_model=SeaIceResponse)
def sea_ice(request: ForecastRequest):
    """Return a masked slice and central empirical scenario interval."""
    scenario = build(request.case, request.method)
    values = scenario.sic[:, request.hour // 2]
    valid = valid_sic(values)
    missing = (
        scenario.land | missing_sic_observation(scenario.observed_sic, scenario.missing)
        | (valid.sum(axis=0) < MIN_MEMBER_FRACTION * len(values))
    )
    finite = np.where(valid, values, np.nan)
    lower = np.full(missing.shape, np.nan)
    upper = lower.copy()
    if (~missing).any():
        lower[~missing], upper[~missing] = np.nanquantile(finite[:, ~missing], [.10, .90], axis=0)
    model_id = "sic-persistence" if request.method == "deterministic" else "sic-block-ensemble"
    return SeaIceResponse(
        meta=meta(request.case, request.method, request.hour, model_id, "fraction"),
        mean=matrix(member_mean(finite, valid), missing),
        interval_80_lower=matrix(lower, missing), interval_80_upper=matrix(upper, missing),
        members={k: matrix(value, missing) for k, value in zip(scenario.member_ids, finite)}
        if request.include_members else None,
    )


@app.get("/icebergs", response_model=IcebergResponse)
def get_icebergs(case: Case = "initial", method: Pairing = "coupled",
                 hour: Annotated[int, Query(ge=0, le=72, multiple_of=2)] = 0):
    """Return the simulated large iceberg trajectory ensemble in EPSG:3031."""
    scenario = build(case, method)
    model_id = "iceberg-constant" if method == "deterministic" else "iceberg-physics-ensemble"
    return IcebergResponse(
        meta=meta(case, method, hour, model_id, "projected meters"), iceberg_id="SIM-01",
        scope=("Synthetic correction of a 100 km iceberg initialization error. "
               if scenario.event == "iceberg_position_correction" else "Synthetic tracked large iceberg. ")
        + "Small icebergs are outside tracking scope.",
        tracks_m=dict(zip(scenario.member_ids, scenario.iceberg_m.tolist())),
        selected_positions_m=dict(zip(scenario.member_ids, scenario.iceberg_m[:, hour // 2].tolist())),
        lead_hours=LEADS.tolist(),
    )


@app.post("/forecast/iceberg", response_model=IcebergResponse)
def iceberg(request: ForecastRequest):
    return get_icebergs(request.case, request.method, request.hour)


@app.post("/scenarios/build", response_model=ScenarioSummary)
def build_scenarios(request: ForecastRequest):
    """Construct a replayable scenario set and return its member alignment metadata."""
    scenario = build(request.case, request.method)
    a, b = scenario.sic[:, -1, 7, 13], scenario.iceberg_m[:, -1, 1]
    corr = float(np.corrcoef(a, b)[0, 1]) if np.std(a) and np.std(b) else None
    return ScenarioSummary(
        scenario_set_id=scenario.id, issue_time=scenario.issue_time, generation_method=scenario.method,
        source_cutoff=scenario.issue_time, dataset_id=scenario.dataset_id, model_version=scenario.model_version,
        scenario_event=scenario.event,
        member_ids=list(scenario.member_ids),
        member_weights=dict.fromkeys(scenario.member_ids, 1 / len(scenario.member_ids)),
        diagnostics={"sic_iceberg_northing_correlation_72h": corr},
    )


@app.get("/quality", response_model=QualityState)
def quality(row: Annotated[int, Query(ge=0, lt=ROWS)], column: Annotated[int, Query(ge=0, lt=COLS)],
            hour: Annotated[int, Query(ge=0, le=72, multiple_of=2)] = 0,
            case: Case = "initial", method: Pairing = "coupled"):
    return cached_field(case, method, "research").evidence(row, column, hour // 2)


@app.post("/hazard/build", response_model=HazardResult)
def hazard(request: HazardQuery):
    grid = cached_field(request.case, request.method, request.vessel)
    if request.scenario_set_id is not None and request.scenario_set_id != grid.scenario.id:
        raise HTTPException(409, "The scenario-set identifier disagrees with the requested replay configuration.")
    return query(grid, request.row, request.column, request.hour // 2)


@app.get("/environment", response_model=EnvironmentResponse)
def environment(case: Case = "initial", method: Pairing = "coupled", vessel: VesselId = "research",
                hour: Annotated[int, Query(ge=0, le=72, multiple_of=2)] = 0):
    grid = cached_field(case, method, vessel)
    scenario, idx = grid.scenario, hour // 2
    observation_missing = missing_sic_observation(scenario.observed_sic, scenario.missing)
    cells = []
    for row in range(ROWS):
        for column in range(COLS):
            evidence = grid.evidence(row, column, idx)
            hazard_known = grid.estimate_available(row, column, idx)
            source_in_scope = not (scenario.land[row, column] or observation_missing[row, column])
            sic_known = source_in_scope and (
                grid.sic_valid[:, idx, row, column].sum() >= MIN_MEMBER_FRACTION * len(scenario.member_ids)
            )
            observation = scenario.observed_sic[row, column]
            cells.append(EnvironmentCell(
                row=row, column=column, quality=evidence["status"],
                sic_age_hours=evidence["sic_age_hours"], land=bool(scenario.land[row, column]),
                restricted=bool(scenario.restricted[row, column]),
                observed_sic=float(observation) if source_in_scope else None,
                forecast_sic=float(grid.mean_sic[idx, row, column]) if sic_known else None,
                sic_spread=float(grid.disagreement[idx, row, column]) if sic_known else None,
                hazard_frequency=float(grid.frequency[idx, row, column]) if hazard_known else None,
            ))
    return EnvironmentResponse(meta=meta(case, method, hour, "joint-hazard-v1", "fraction"),
                               cells=cells, x_m=X_M.tolist(), y_m=Y_M.tolist(),
                               start=tuple(REGION["start"]), goal=tuple(REGION["goal"]),
                               vessels=list(VESSELS.values()))


@lru_cache(maxsize=48)
def plan(case: Case, method: Pairing, vessel: VesselId, start: tuple[int, int],
         goal: tuple[int, int], departure: datetime) -> dict[RouteMode, Route]:
    grid = cached_field(case, method, vessel)
    return optimize(grid, start, goal, departure)


@app.post("/observations/value", response_model=ObservationValueResponse)
def observation_value(request: OptimizeRequest):
    """Score hypothetical observations with synthetic posterior scenario partitions."""
    grid = cached_field(request.case, request.method, request.vessel)
    depart = request.departure_at(grid)
    if request.method == "deterministic":
        raise HTTPException(422, "VOI needs a valid departure and probabilistic scenarios.")
    routes = route_candidates(RouteGraph(grid), request.start, request.goal, depart)
    if not routes:
        raise HTTPException(409, "No feasible candidate routes for observation valuation.")
    lead = int((depart - grid.scenario.issue_time).total_seconds() / 3600)
    return {"scenario_set_id": grid.scenario.id, "candidates": score_candidates(grid.scenario, routes, lead)}


@app.post("/route/optimize", response_model=OptimizeResponse)
def route_optimize(request: OptimizeRequest):
    grid = cached_field(request.case, request.method, request.vessel)
    departure = request.departure_at(grid)
    found = plan(request.case, request.method, request.vessel, request.start, request.goal, departure)
    if not found:
        logger.info("%s", json.dumps({"event": "route_abstention", "scenario_set_id": grid.scenario.id,
                                      "departure_time": departure.isoformat(), "vessel": request.vessel}))
        raise HTTPException(409, "No feasible assessed corridor within the available forecast horizon.")
    return {"routes": {mode: store(route, grid, mode) for mode, route in found.items()},
            "case": request.case, "method": request.method}


@app.post("/route/replan", response_model=ReplanTrace)
def route_replan(request: ReplanRequest):
    """Apply a simulated update to a planned departure and return an auditable decision."""
    item = stored(request.route_id)
    vessel = item.grid.vessel
    updated = field(build(request.case, item.grid.scenario.method), vessel)
    if updated.scenario.issue_time < item.grid.scenario.issue_time:
        raise HTTPException(409, "Selected update predates the route's forecast issue.")
    if item.route.depart < updated.scenario.issue_time:
        raise HTTPException(409, "This replay supports updates through planned departure.")
    try:
        time_bin(updated, item.route.depart)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    trace, selected = evaluate(item.route, item.grid, updated, item.mode, request.policy)
    route = store(selected, updated, item.mode) if selected else None
    logger.info("%s", json.dumps({
        "event": "route_replan", "route_id": request.route_id, "scenario_set_id": updated.scenario.id,
        "decision": trace["decision"], "triggers": trace["trigger_conditions"],
    }))
    return {**trace, "old_route_id": request.route_id,
            "new_route_id": route["route_id"] if route else None, "route": route}


@app.get("/route/{route_id}", response_model=RouteDecision)
def route_by_id(route_id: str):
    item = stored(route_id)
    return {"route_id": route_id, **item.route.public(item.grid, item.mode)}


@lru_cache(maxsize=1)
def sequential_validation_report():
    path = ROOT / "data/evaluation/scientific_validation/sequential/results.json"
    if not path.is_file():
        raise HTTPException(503, "Sequential simulation replay is unavailable.")
    return json.loads(path.read_text())


@app.get("/validation/sequential/{episode_id}/{policy}")
def sequential_validation_replay(episode_id: str, policy: Literal["R0", "R1", "R2", "R3", "R4"]):
    """Read a verified synthetic voyage with its release schedule and decision history."""
    report = sequential_validation_report()
    episode = next((item for item in report["episodes"] if item["episode"] == episode_id), None)
    if episode is None:
        raise HTTPException(404, "Unknown sequential simulation episode.")
    return {"provenance": report["label"], "episode": episode_id, "policy": policy,
            "family": episode["family"], "releases": episode["releases"], "voyage": episode["policies"][policy]}


@lru_cache(maxsize=1)
def observation_validation_report():
    directory = ROOT / "data/evaluation/scientific_validation/observation_acquisition"
    if not (directory / "results.json").is_file():
        raise HTTPException(503, "Observation acquisition replay is unavailable.")
    report = json.loads((directory / "results.json").read_text())
    runtime_path = directory / "runtime.json"
    return report, json.loads(runtime_path.read_text()) if runtime_path.is_file() else None


@app.get("/validation/observations/{episode_id}/{policy}")
def observation_validation_replay(episode_id: str, policy: Literal["V0", "V1", "V2", "V3", "V4", "V5"]):
    """Read an offline synthetic observation decision and its voyage history."""
    report, runtime = observation_validation_report()
    episode = next((item for item in report["episodes"] if item["episode"] == episode_id), None)
    if episode is None:
        raise HTTPException(404, "Unknown observation acquisition episode.")
    return {"provenance": report["label"], "episode": episode_id, "policy": policy,
            "family": episode["family"], "voyage": episode["policies"][policy], "study_runtime": runtime}


@lru_cache(maxsize=1)
def integrated_voyages():
    folder = ROOT / "data/evaluation/scientific_validation/integrated"
    try:
        summary = json.loads((folder / "summary.json").read_text())
        blob = (folder / "voyages.json.gz").read_bytes()
        if hashlib.sha256(blob).hexdigest() != summary["voyage_sha256"]:
            raise ValueError("Voyage ledger checksum mismatch")
        return json.loads(gzip.decompress(blob))
    except (OSError, EOFError, KeyError, ValueError) as exc:
        raise HTTPException(503, "Verified integrated voyage replay is unavailable.") from exc


@app.get("/validation/integrated/{episode}/{system}")
def integrated_replay(episode: Annotated[int, PathParam(ge=0)], system: Literal["S0", "S1", "S2", "S3", "S4", "S5"]):
    rows = integrated_voyages()
    if episode >= len(rows):
        raise HTTPException(404, "Unknown integrated simulation episode.")
    row = rows[episode]
    return {"provenance": "SYNTHETIC / CONTROLLED SIMULATION", "seed": row["seed"],
            "family": row["family"], "system": system, "voyage": row["systems"][system]}


MODEL_FILES: dict[str, tuple[str, Path, list[str]]] = {
    "historical-baselines": (
        "archival-observation-date", ROOT / "data/archive/baseline_metrics.json",
        ["Reprocessed SIC and USNIC records with original availability unverified."],
    ),
    "historical-temporal-cnn": (
        "archival-observation-date", ROOT / "data/archive/sic_temporal_cnn_metrics.json",
        ["Small regional CNN benchmark with SIC-only inputs."],
    ),
    "prescribed-iceberg-drift": (
        "prescribed-forcing", ROOT / "data/archive/prescribed_iceberg_metrics.json",
        ["Retrospective ERA5/GLORYS forcing with direct-date scatterometer targets."],
    ),
    "issue-time-sic": (
        "issue-time-realistic", ROOT / "data/archive/nrt_sic_metrics.json",
        ["Sea-ice persistence only. Input vintages were gated by retained release metadata."],
    ),
    "issue-time-sic-routes": (
        "issue-time-realistic", ROOT / "data/archive/nrt_route_metrics.json",
        ["Controlled sea-ice-only route benchmark. Icebergs, currents, winds, and bathymetry were unassessed."],
    ),
    "synthetic-ablations": (
        "synthetic-fixture", ROOT / "data/synthetic_metrics.json",
        ["Controlled fixture evaluation. Limitations and negative results accompany metrics."],
    ),
    "route-benchmarks": (
        "synthetic-fixture", ROOT / "data/route_benchmarks.json",
        ["Coupling and observation-quality sensitivity, plus exhaustive small-grid routing."],
    ),
    "voi-control": (
        "synthetic-fixture", ROOT / "data/voi_control.json",
        ["Exploratory controlled decision mechanism."],
    ),
}
EVALUATION_DIR = ROOT / "data" / "evaluation" / config("evaluation")["version"]


@app.get("/model/{model_id}", response_model=ModelResponse)
def model(model_id: str):
    if model_id not in MODEL_FILES:
        raise HTTPException(404, "Unknown model report.")
    provenance, path, limitations = MODEL_FILES[model_id]
    updated = EVALUATION_DIR / path.name
    selected = updated if updated.is_file() else path
    report = json.loads(selected.read_text()) if selected.is_file() else None
    version = report.get("model_version", "0.1.0") if report else "0.1.0"
    return ModelResponse(id=model_id, version=version, provenance=provenance, report=report, limitations=limitations)


def bundle_path() -> Path | None:
    configured = os.getenv("POLARIS_SOURCE_BUNDLE")
    return Path(configured) if configured and Path(configured).is_file() else None


@app.get("/source-bundle", include_in_schema=False, response_model=None)
def source_bundle():
    path = bundle_path()
    if path is not None:
        return FileResponse(path, filename=path.name, media_type="application/zip")
    raise HTTPException(404, "The local source package is not configured for this instance.")


@app.get("/docs", include_in_schema=False, response_model=None)
def docs():
    if not (assets / "swagger-ui-bundle.js").is_file():
        return RedirectResponse("/openapi.json")
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="PolaRIS API documentation",
        swagger_js_url="/assets/swagger-ui-bundle.js",
        swagger_css_url="/assets/swagger-ui.css",
        swagger_favicon_url="/assets/favicon-32x32.png",
        swagger_ui_parameters={"validatorUrl": None},
    )


@app.get("/redoc", include_in_schema=False, response_model=None)
def alternate_docs():
    return RedirectResponse("/docs")


@app.get("/", include_in_schema=False, response_model=None)
def home():
    index = ROOT / "frontend/dist/index.html"
    if index.exists():
        return FileResponse(index)
    return RedirectResponse("/docs")


assets = ROOT / "frontend/dist/assets"
if assets.exists():
    app.mount("/assets", StaticFiles(directory=assets), name="assets")
