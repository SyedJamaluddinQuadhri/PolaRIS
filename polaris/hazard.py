"""Vessel-specific exposure fields, constraint masks and auditable point queries."""

from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

import numpy as np
from pydantic import BaseModel, Field

from polaris.data import config
from polaris.quality import assess, missing_sic_observation
from polaris.quality import valid_sic as valid_sic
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
MIN_MEMBER_FRACTION = .75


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
    valid_members: np.ndarray
    supported: np.ndarray
    complete: np.ndarray
    sic_valid: np.ndarray
    vector_validity: dict[str, np.ndarray]

    def estimate_available(self, row: int, column: int, bin_index: int) -> bool:
        return bool(self.supported[bin_index, row, column] and not (
            self.scenario.land[row, column] or missing_sic_observation(
                self.scenario.observed_sic[row, column], self.scenario.missing[row, column]
            )
        ))

    def evidence(self, row: int, column: int, bin_index: int) -> dict:
        idx = (bin_index, row, column)
        count = int(self.valid_members[:, bin_index, row, column].sum())
        reasons = []
        if not self.sic_valid[:, bin_index, row, column].any() and not self.scenario.land[row, column]:
            reasons.append("SIC_MISSING")
        for component, valid in self.vector_validity.items():
            if not valid[:, bin_index].all():
                reasons.append(f"{component}_FORECAST_MISSING")
        if count < len(self.scenario.member_ids):
            reasons.append("PARTIAL_ENSEMBLE" if self.supported[idx] else "INSUFFICIENT_ENSEMBLE")
        return assess(self.scenario, row, column, bin_index, float(self.disagreement[idx]),
                      reason_codes=reasons, numerical_support=bool(self.supported[idx]),
                      member_missing_fraction=1 - count / len(self.scenario.member_ids))


def member_mean(values: np.ndarray, valid: np.ndarray) -> np.ndarray:
    count = valid.sum(axis=0)
    return np.divide(np.sum(values, axis=0, where=valid), count,
                     out=np.full(count.shape, np.nan), where=count > 0)


def field(scenario: ScenarioSet, vessel: VesselProfile) -> HazardField:
    sic_valid = valid_sic(scenario.sic)
    sic = np.where(sic_valid, scenario.sic, np.nan)
    friction = sic / vessel.ice_limit
    event = sic >= vessel.ice_limit
    severity = friction**2
    vector_validity = {}
    for component, enabled, values, coefficient in (
        ("WIND", scenario.assess_wind, scenario.wind_m_s, .007),
        ("CURRENT", scenario.assess_current, scenario.current_m_s, .10),
    ):
        if enabled:
            speed = np.hypot(values[..., 0], values[..., 1])
            valid = np.isfinite(speed)
            vector_validity[component] = valid
            severity += (coefficient * np.where(valid, speed, np.nan))[..., None, None]
    blocked_berg = np.zeros(sic.shape[1:], dtype=bool)
    if scenario.assess_icebergs:
        coordinates = scenario.iceberg_m
        track_valid = np.isfinite(coordinates).all(axis=-1)
        vector_validity["ICEBERG"] = track_valid
        coordinates = np.where(track_valid[..., None], coordinates, np.nan)
        col, row = np.meshgrid(scenario.x_m, scenario.y_m)
        distance = np.hypot(
            col[None, None] - coordinates[..., 0, None, None],
            row[None, None] - coordinates[..., 1, None, None],
        ) / 1_000
        proximity = np.clip(1 - distance / (vessel.clearance_km * 4), 0, 1)
        severity += 2.3 * proximity**2
        event |= distance <= vessel.clearance_km
        center = member_mean(coordinates, np.broadcast_to(track_valid[..., None], coordinates.shape))
        center_distance = np.hypot(col[None] - center[:, 0, None, None],
                                   row[None] - center[:, 1, None, None]) / 1000
        blocked_berg = center_distance <= vessel.clearance_km
    valid = np.isfinite(severity)
    supported = valid.sum(axis=0) >= MIN_MEMBER_FRACTION * len(scenario.member_ids)
    mean_sic = member_mean(sic, sic_valid)
    disagreement = np.sqrt(member_mean((sic - mean_sic)**2, sic_valid))
    return HazardField(
        scenario, vessel, severity, np.where(supported, member_mean(event, valid), np.nan),
        disagreement, mean_sic, scenario.land | scenario.restricted,
        member_mean(sic >= vessel.ice_limit, sic_valid) >= .60, blocked_berg,
        valid, supported, np.asarray(valid.all(axis=0)), sic_valid, vector_validity,
    )


@lru_cache(maxsize=32)
def cached_field(case: Case, method: Pairing, vessel_id: str) -> HazardField:
    return field(build(case, method), VESSELS[vessel_id])


def query(grid: HazardField, row: int, column: int, bin_index: int) -> dict:
    scenario = grid.scenario
    idx = (bin_index, row, column)
    evidence = grid.evidence(row, column, bin_index)
    constraints = []
    if grid.blocked_land[row, column]:
        constraints.append("LAND" if scenario.land[row, column] else "SIMULATED_RESTRICTED_AREA")
    if grid.blocked_ice[idx]:
        constraints.append("VESSEL_ICE_LIMIT")
    if grid.blocked_berg[idx]:
        constraints.append("TRACKED_ICEBERG_BUFFER")
    known = grid.estimate_available(row, column, bin_index)
    return {
        "row": row, "column": column, "x_m": float(scenario.x_m[column]), "y_m": float(scenario.y_m[row]),
        "valid_time": (scenario.issue_time + timedelta(hours=int(LEADS[bin_index]))).isoformat(),
        "forecast_issue_time": scenario.issue_time.isoformat(),
        "source_cutoff": scenario.issue_time.isoformat(),
        "dataset_id": scenario.dataset_id, "model_version": scenario.model_version,
        "vessel_id": grid.vessel.id, "scenario_set_id": scenario.id,
        "valid_member_count": int(grid.valid_members[:, bin_index, row, column].sum()),
        "total_member_count": len(scenario.member_ids),
        "event_definition": ("Scenario SIC reaches vessel limit or tracked iceberg enters clearance buffer."
                             if scenario.assess_icebergs else "Scenario SIC reaches the illustrative vessel limit."),
        "event_frequency": float(grid.frequency[idx]) if known else None,
        "severity_by_member": {
            member: float(value)
            for member, value in zip(scenario.member_ids, grid.severity[:, bin_index, row, column])
            if np.isfinite(value)
        } if known else None,
        "constraints": constraints, "evidence": evidence, "provenance": scenario.provenance.value,
    }
