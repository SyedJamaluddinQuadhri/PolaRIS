"""Replay frozen issue-time SIC forecasts with strictly as-of interval fitting."""

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from math import isclose
from pathlib import Path

import numpy as np
import xarray as xr

from polaris.calibration import (
    MIN_REGIME_CELLS,
    MIN_REGIME_ISSUES,
    SIC_REGIME_BOUNDS,
    SIC_REGIME_NAMES,
    interval_diagnostics,
    issue_radius,
    regime_radii,
    sic_regime,
)
from polaris.data import Mode, SourceTime, chronological_splits, eligible, sha256
from polaris.forecast import empirical_radius
from polaris.issued_sic import LEADS, cached_vintages, choose_record

LEVELS = (.8, .95)


@dataclass(frozen=True)
class ForecastCase:
    issue: datetime
    input_index: int
    target_index: int


def forecast_cases(issue_days: list[str], days: list[date], sources: list[SourceTime],
                   lead_hours: int) -> list[ForecastCase]:
    calendar = {day: i for i, day in enumerate(days)}
    result = []
    for day in issue_days:
        issue = datetime.fromisoformat(day).replace(tzinfo=UTC)
        match = choose_record(sources, issue)
        if match is not None:
            target = calendar[issue.date() + timedelta(hours=lead_hours)]
            result.append(ForecastCase(issue, match, target))
    return result


def as_of_cases(cases: list[ForecastCase], sources: list[SourceTime], cutoff: datetime) -> list[ForecastCase]:
    return [case for case in cases
            if case.issue < cutoff and eligible(sources[case.target_index], cutoff, Mode.REALISTIC)]


def issue_ages(cases: list[ForecastCase], sources: list[SourceTime]) -> np.ndarray:
    return np.array([(case.issue - sources[case.input_index].valid_at).total_seconds() / 3600 for case in cases])


def compare_sic(values: np.ndarray, days: list[date], sources: list[SourceTime], splits: dict,
                cutoff: datetime, frozen: dict, lead: int) -> dict:
    validation = forecast_cases(splits["validation"]["issue_dates"], days, sources, lead)
    causal = as_of_cases(validation, sources, cutoff)
    if not causal:
        raise ValueError(f"No calibration labels were available before the first test issue at lead {lead}.")

    # Fit all widths before constructing the test arrays.
    raw_residuals = values[[case.target_index for case in validation]] - values[
        [case.input_index for case in validation]
    ]
    causal_prediction = values[[case.input_index for case in causal]]
    residuals = values[[case.target_index for case in causal]] - causal_prediction
    fits: dict[float, dict[str, dict]] = {}
    for nominal in LEVELS:
        original = empirical_radius(raw_residuals, nominal)
        pooled = empirical_radius(residuals, nominal)
        blocked, count = issue_radius(residuals, nominal)
        if blocked is None:
            raise ValueError("No finite issue-level calibration residuals.")
        fits[nominal] = {
            "frozen_retrospective_pool": {"radius": original},
            "as_of_pool": {"radius": pooled},
            "as_of_issue_blocks": {"radius": blocked, "issue_count": count},
            "as_of_regime_issue_blocks": {"radii": regime_radii(causal_prediction, residuals, nominal, blocked)},
        }

    test = forecast_cases(splits["test"]["issue_dates"], days, sources, lead)
    if not test:
        raise ValueError("No held-out issue with an admissible SIC input.")
    prediction = values[[case.input_index for case in test]]
    actual = values[[case.target_index for case in test]]
    test_regimes = sic_regime(prediction)
    ages = issue_ages(test, sources)
    fit_ages = issue_ages(causal, sources)
    within_age_support = (ages >= fit_ages.min()) & (ages <= fit_ages.max())
    levels = {}
    for nominal, methods in fits.items():
        comparison: dict[str, dict] = {}
        for name, parameters in methods.items():
            radius = parameters.get("radius")
            if radius is None:
                by_regime = parameters["radii"]
                radius = np.array([by_regime[key]["radius"] for key in SIC_REGIME_NAMES])[test_regimes.clip(min=0)]
                radius = np.where(test_regimes < 0, np.nan, radius)
            # Preserve the archived floating-point path for the scalar baseline.
            lower = np.maximum(prediction - radius, 0)
            upper = np.minimum(prediction + radius, 1)
            summary = interval_diagnostics(actual, lower, upper, nominal)
            comparison[name] = {
                "fit": parameters,
                "overall": summary,
                "by_forecast_sic_regime": {
                    key: interval_diagnostics(np.where(test_regimes == i, actual, np.nan), lower, upper, nominal)
                    for i, key in enumerate(SIC_REGIME_NAMES)
                },
                "by_input_age_support": {
                    key: interval_diagnostics(actual[rows], lower[rows], upper[rows], nominal)
                    for key, rows in (("within_calibration_range", within_age_support),
                                      ("outside_calibration_range", ~within_age_support))
                },
            }
        level = str(int(100 * nominal))
        ref = frozen[f"interval_{level}"]
        reproduced = comparison["frozen_retrospective_pool"]["overall"]
        if reproduced["n"] != ref["n"] or any(
            not isclose(reproduced[key], ref[key], rel_tol=1e-7, abs_tol=1e-8)
            for key in ("coverage", "mean_width")
        ) or not isclose(methods["frozen_retrospective_pool"]["radius"], ref["validation_radius"], abs_tol=1e-8):
            raise ValueError(f"Frozen SIC baseline differs from the replay at lead {lead}, level {level}.")
        levels[level] = comparison

    def case_metadata(case: ForecastCase) -> dict:
        source, truth = sources[case.input_index], sources[case.target_index]
        return {
            "issued_at": case.issue.isoformat(),
            "input_day": days[case.input_index].isoformat(),
            "input_valid_at": source.valid_at.isoformat(),
            "input_available_at": source.available_at.isoformat() if source.available_at else None,
            "input_age_hours": (case.issue - source.valid_at).total_seconds() / 3600,
            "target_day": days[case.target_index].isoformat(),
            "target_available_at": truth.available_at.isoformat() if truth.available_at else None,
        }

    return {
        "retrospective_validation_issue_count": len(validation),
        "as_of_calibration_issue_count": len(causal),
        "calibration_input_age_hours": [float(fit_ages.min()), float(fit_ages.max())],
        "held_out_issue_count": len(test),
        "as_of_calibration_cases": [case_metadata(case) for case in causal],
        "excluded_validation_cases": [case_metadata(case) for case in validation if case not in causal],
        "held_out_cases": [case_metadata(case) for case in test],
        "levels": levels,
    }


def forecast_calibration_report(archive: Path, frozen: Path) -> dict:
    manifest_path = archive / "nrt_source_manifest.json"
    frozen_sic_path = frozen / "nrt_sic_metrics.json"
    iceberg_audit_path = archive / "operational_archive_audit.json"
    prescribed_path = frozen / "prescribed_iceberg_metrics.json"
    synthetic_path = frozen / "synthetic_metrics.json"
    manifest = json.loads(manifest_path.read_text())
    cube_path = archive / manifest["cube"]["name"]
    if sha256(cube_path) != manifest["cube"]["sha256"]:
        raise ValueError("Cached SIC cube differs from the retained source manifest.")
    with xr.open_dataset(cube_path, engine="h5netcdf") as cube:
        days, _, sources = cached_vintages(cube, manifest)
        values = cube.sic.values
    splits = chronological_splits(days)
    cutoff = datetime.fromisoformat(splits["test"]["issue_dates"][0]).replace(tzinfo=UTC)
    original = json.loads(frozen_sic_path.read_text())
    results = {
        str(lead): compare_sic(values, days, sources, splits, cutoff, original["sic_by_lead_hours"][str(lead)], lead)
        for lead in LEADS
    }
    audit = json.loads(iceberg_audit_path.read_text())
    prescribed = json.loads(prescribed_path.read_text())
    synthetic = json.loads(synthetic_path.read_text())
    return {
        "protocol": "phase3-forecast-calibration-v1",
        "input_digests": {
            path.name: sha256(path)
            for path in (manifest_path, cube_path, frozen_sic_path, iceberg_audit_path, prescribed_path, synthetic_path)
        },
        "sic": {
            "mode": Mode.REALISTIC.value,
            "splits": splits,
            "calibration_label_cutoff": cutoff.isoformat(),
            "methods": {
                "frozen_retrospective_pool": "Original pooled validation pixel quantile for reproduction.",
                "as_of_pool": "Pooled validation pixel quantile using labels available at the calibration cutoff.",
                "as_of_issue_blocks": "Nominal empirical quantile of per-issue nominal absolute-error quantiles.",
                "as_of_regime_issue_blocks": "Same issue-block rule fitted separately within forecast-SIC regimes.",
            },
            "regime_definition": {"names": SIC_REGIME_NAMES, "bounds": SIC_REGIME_BOUNDS,
                                  "min_cells": MIN_REGIME_CELLS, "min_issues": MIN_REGIME_ISSUES},
            "by_lead_hours": results,
        },
        "iceberg": {
            "issue_time_exact_matched_targets": audit["usnic"]["exact_short_lead_pairs"],
            "prescribed_forcing_reference": prescribed["matched_iceberg_by_lead_hours"],
            "synthetic_member_spread_reference": {
                lead: {level: metrics["iceberg"] for level, metrics in levels.items()}
                for lead, levels in synthetic["ensemble_coverage"].items()
            },
            "scope": "Iceberg diagnostics only. Prescribed forcing and simulator cases have separate provenance.",
        },
        "limitations": [
            "Issue-block quantiles are empirical. Adjacent issues, overlapping forecast windows and spatially "
            "correlated pixels limit interpretation. No marginal or simultaneous coverage guarantee is claimed.",
            "The retained-vintage issue-time rule and original 13 evaluation dates are preserved. Older test inputs "
            "extend beyond the fitted validation ages.",
            "The 80% and 95% widths can depart from nominal coverage under seasonal or source shifts.",
        ],
    }
