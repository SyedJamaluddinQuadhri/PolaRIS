"""Vessel-specific exposure fields, constraint masks and auditable point queries."""

from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

import numpy as np
from pydantic import BaseModel, Field

from polaris.data import config
from polaris.quality import Quality, assess
from polaris.scenarios import LEADS, Case, Pairing, ScenarioSet, build


class VesselProfile(BaseModel):
    id: str
    label: str
    speed_kmh: float = Field(gt=0)
    ice_limit: float = Field(gt=0, le=1)
    clearance_km: float = Field(gt=0)
    fuel_per_km: float = Field(gt=0)
    ice_fuel_coefficient: float = Field(ge=0)
    risk_preference: float = Field(gt=0)


VESSELS = {v["id"]: VesselProfile.model_validate(v) for v in config("vessels")}


@dataclass(frozen=True)
class HazardField:
    scenario: ScenarioSet
    vessel: VesselProfile
    severity: np.ndarray
    frequency: np.ndarray
    disagreement: np.ndarray
    mean_sic: np.ndarray
    blocked_land: np.ndarray
    blocked_ice: np.ndarray
    blocked_berg: np.ndarray


def field(scenario: ScenarioSet, vessel: VesselProfile) -> HazardField:
    sic = np.nan_to_num(scenario.sic, nan=0)
    friction = sic / vessel.ice_limit
    event = sic >= vessel.ice_limit
    severity = friction**2
    blocked_berg = np.zeros(sic.shape[1:], dtype=bool)
    if scenario.assess_icebergs:
        col, row = np.meshgrid(scenario.x_m, scenario.y_m)
        distance = np.hypot(
            col[None, None] - scenario.iceberg_m[..., 0, None, None],
            row[None, None] - scenario.iceberg_m[..., 1, None, None],
        ) / 1_000
        wind_speed = np.linalg.norm(scenario.wind_m_s, axis=-1)[..., None, None]
        current = np.linalg.norm(scenario.current_m_s, axis=-1)[..., None, None]
        proximity = np.clip(1 - distance / (vessel.clearance_km * 4), 0, 1)
        severity += 2.3 * proximity**2 + .007 * wind_speed + .10 * current
        event |= distance <= vessel.clearance_km
        center = scenario.iceberg_m.mean(axis=0)
        center_distance = np.hypot(col[None] - center[:, 0, None, None],
                                   row[None] - center[:, 1, None, None]) / 1000
        blocked_berg = center_distance <= vessel.clearance_km
    return HazardField(scenario, vessel, severity, event.mean(axis=0), sic.std(axis=0),
                       sic.mean(axis=0), scenario.land | scenario.restricted,
                       (sic >= vessel.ice_limit).mean(axis=0) >= .60,
                       blocked_berg)


@lru_cache(maxsize=32)
def cached_field(case: Case, method: Pairing, vessel_id: str) -> HazardField:
    return field(build(case, method), VESSELS[vessel_id])


def query(grid: HazardField, row: int, column: int, bin_index: int) -> dict:
    scenario = grid.scenario
    idx = (bin_index, row, column)
    evidence = assess(scenario, row, column, bin_index, float(grid.disagreement[idx]))
    constraints = []
    if grid.blocked_land[row, column]:
        constraints.append("LAND" if scenario.land[row, column] else "SIMULATED_RESTRICTED_AREA")
    if grid.blocked_ice[idx]:
        constraints.append("VESSEL_ICE_LIMIT")
    if grid.blocked_berg[idx]:
        constraints.append("TRACKED_ICEBERG_BUFFER")
    unknown = evidence["status"] == Quality.INSUFFICIENT
    return {
        "row": row, "column": column, "x_m": float(scenario.x_m[column]), "y_m": float(scenario.y_m[row]),
        "valid_time": (scenario.issue_time + timedelta(hours=int(LEADS[bin_index]))).isoformat(),
        "vessel_id": grid.vessel.id, "scenario_set_id": scenario.id,
        "event_definition": ("Scenario SIC reaches vessel limit or tracked iceberg enters clearance buffer."
                             if scenario.assess_icebergs else "Scenario SIC reaches the illustrative vessel limit."),
        "event_frequency": None if unknown else float(grid.frequency[idx]),
        "severity_by_member": None if unknown else dict(zip(
            scenario.member_ids, grid.severity[:, bin_index, row, column].tolist())),
        "constraints": constraints, "evidence": evidence, "provenance": scenario.provenance.value,
    }
