"""Evidence classifications computed independently of hazard probabilities."""

from datetime import timedelta
from enum import StrEnum

from polaris.scenarios import LEADS, ScenarioSet


class Quality(StrEnum):
    OBSERVED = "OBSERVED_ASSESSED"
    FORECAST = "FORECAST_ASSESSED"
    LOW = "LOW_CONFIDENCE"
    INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


def assess(scenario: ScenarioSet, y: int, x: int, bin_index: int, disagreement: float) -> dict:
    lead_hours = int(LEADS[bin_index])
    reasons = ["LARGE_TRACKED_ICEBERGS_ONLY" if scenario.assess_icebergs else "ICEBERGS_NOT_ASSESSED"]
    sic_age = float(scenario.sic_age_h[y, x])
    insufficient = bool(scenario.land[y, x] or scenario.missing[y, x])
    if scenario.land[y, x]:
        reasons.append("OUTSIDE_SENSOR_SCOPE")
    if scenario.missing[y, x]:
        reasons.append("SIC_MISSING")
    if sic_age > 24:
        reasons.append("STALE_SIC")
    if scenario.iceberg_age_h is not None and scenario.iceberg_age_h > 48:
        reasons.append("STALE_ICEBERG")
    if disagreement > .18:
        reasons.append("MODEL_DISAGREEMENT")
    if lead_hours > 60:
        reasons.append("LONG_FORECAST_LEAD")
    if scenario.calibration == "deterministic":
        reasons.append("FORECAST_UNCALIBRATED")

    if insufficient:
        status = Quality.INSUFFICIENT
    elif len(reasons) > 1 or not scenario.assess_icebergs:
        status = Quality.LOW
    elif lead_hours == 0:
        status = Quality.OBSERVED
    else:
        status = Quality.FORECAST
    return {
        "status": status, "reason_codes": reasons, "score_version": "evidence-v1",
        "sic_age_hours": None if insufficient else sic_age,
        "iceberg_age_hours": scenario.iceberg_age_h,
        "last_observed_at": None if insufficient else (
            scenario.issue_time - timedelta(hours=sic_age)
        ).isoformat(),
        "missing_fraction": float(insufficient),
        "lead_hours": lead_hours, "row": y, "column": x,
    }
