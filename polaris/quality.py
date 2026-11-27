"""Evidence classifications computed independently of hazard probabilities."""

from datetime import timedelta
from enum import StrEnum

import numpy as np
from numpy.typing import ArrayLike

from polaris.data import config
from polaris.scenarios import LEADS, ScenarioSet

FRESHNESS = config("evidence")
EXCLUDED_EVIDENCE_REASONS = frozenset({
    "SIC_MISSING", "OUTSIDE_SENSOR_SCOPE", "SIC_OBSERVATION_UNAVAILABLE", "SIC_OBSERVATION_TOO_OLD",
    "ICEBERG_OBSERVATION_UNAVAILABLE", "ICEBERG_OBSERVATION_TOO_OLD",
})


class Quality(StrEnum):
    OBSERVED = "OBSERVED_ASSESSED"
    FORECAST = "FORECAST_ASSESSED"
    LOW = "LOW_CONFIDENCE"
    INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


def valid_sic(values: ArrayLike) -> np.ndarray:
    sic = np.asarray(values)
    return np.isfinite(sic) & (sic >= 0) & (sic <= 1)


def missing_sic_observation(values: ArrayLike, missing: ArrayLike) -> np.ndarray:
    return np.asarray(missing) | ~valid_sic(values)


def freshness_reason(source: str, age: float | None) -> str | None:
    label = source.upper()
    if age is None or not np.isfinite(age) or age < 0:
        return f"{label}_OBSERVATION_UNAVAILABLE"
    rule = FRESHNESS[source]
    if age > rule["exclude_after_hours"]:
        return f"{label}_OBSERVATION_TOO_OLD"
    if age > rule["review_after_hours"]:
        return f"STALE_{label}"
    return None


def excluded_observation_cells(scenario: ScenarioSet) -> np.ndarray:
    iceberg_reason = freshness_reason("iceberg", scenario.iceberg_age_h) if scenario.assess_icebergs else None
    age = scenario.sic_age_h
    return (missing_sic_observation(scenario.observed_sic, scenario.missing)
            | (iceberg_reason in EXCLUDED_EVIDENCE_REASONS)
            | ~np.isfinite(age) | (age < 0) | (age > FRESHNESS["sic"]["exclude_after_hours"]))


def assess(scenario: ScenarioSet, y: int, x: int, bin_index: int, disagreement: float, *,
           reason_codes: list[str], numerical_support: bool, member_missing_fraction: float) -> dict:
    lead_hours = int(LEADS[bin_index])
    reasons = ["LARGE_TRACKED_ICEBERGS_ONLY" if scenario.assess_icebergs else "ICEBERGS_NOT_ASSESSED"]
    sic_age = float(scenario.sic_age_h[y, x])
    land = scenario.land[y, x]
    missing = scenario.missing[y, x] or (
        not land and missing_sic_observation(scenario.observed_sic[y, x], False)
    )
    observation_gap = bool(land or missing)
    if scenario.land[y, x]:
        reasons.append("OUTSIDE_SENSOR_SCOPE")
    if missing:
        reasons.append("SIC_MISSING")
    reasons.extend(reason for reason in reason_codes if reason not in reasons)
    sic_reason = freshness_reason("sic", sic_age)
    iceberg_reason = freshness_reason("iceberg", scenario.iceberg_age_h) if scenario.assess_icebergs else None
    reasons.extend(reason for reason in (sic_reason, iceberg_reason) if reason is not None)
    if disagreement > .18:
        reasons.append("MODEL_DISAGREEMENT")
    if lead_hours > 60:
        reasons.append("LONG_FORECAST_LEAD")
    if scenario.calibration == "deterministic":
        reasons.append("FORECAST_UNCALIBRATED")

    if not numerical_support or EXCLUDED_EVIDENCE_REASONS.intersection(reasons):
        status = Quality.INSUFFICIENT
    elif len(reasons) > 1 or not scenario.assess_icebergs:
        status = Quality.LOW
    elif lead_hours == 0:
        status = Quality.OBSERVED
    else:
        status = Quality.FORECAST
    sic_unavailable = observation_gap or sic_reason == "SIC_OBSERVATION_UNAVAILABLE"
    return {
        "status": status, "reason_codes": reasons, "score_version": FRESHNESS["version"],
        "sic_age_hours": None if sic_unavailable else sic_age,
        "iceberg_age_hours": None if iceberg_reason == "ICEBERG_OBSERVATION_UNAVAILABLE" else (
            scenario.iceberg_age_h if scenario.assess_icebergs else None
        ),
        "last_observed_at": None if sic_unavailable else (
            scenario.issue_time - timedelta(hours=sic_age)
        ).isoformat(),
        "missing_fraction": 1. if observation_gap else member_missing_fraction,
        "lead_hours": lead_hours, "row": y, "column": x,
    }
