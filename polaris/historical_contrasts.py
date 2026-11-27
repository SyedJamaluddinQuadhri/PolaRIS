"""Descriptive paired forecast contrasts on the protocol's frozen issue and track sets."""

from datetime import UTC, datetime
from math import isclose
from pathlib import Path
from statistics import mean

import numpy as np
import pandas as pd
import xarray as xr

from polaris.calibration import SIC_REGIME_NAMES, interval_diagnostics, sic_regime
from polaris.data import ROOT, Mode, chronological_splits, sha256
from polaris.evaluate import sample_metrics
from polaris.forecast_calibration import LEVELS, as_of_cases, forecast_cases
from polaris.historical_drift import MODELS
from polaris.historical_eligibility import checked, read_json
from polaris.issued_sic import LEADS, cached_vintages

METHODS = ("as_of_pool", "as_of_issue_blocks", "as_of_regime_issue_blocks")


def paired_difference(alternative: list[float], baseline: list[float]) -> dict:
    """Summarize paired losses with equal weight per supplied comparison unit."""
    delta = [a - b for a, b in zip(alternative, baseline, strict=True)]
    if not all(np.isfinite(delta)):
        raise ValueError("Paired contrasts require common finite outcomes.")
    return {"pairs": len(delta), "mean_difference": mean(delta) if delta else None,
            "lower": sum(d < -1e-12 for d in delta), "higher": sum(d > 1e-12 for d in delta),
            "tied": sum(abs(d) <= 1e-12 for d in delta)}


def sic_contrasts(archive: Path, fit_file: Path) -> dict:
    calibration = read_json(fit_file)
    pins = calibration["input_digests"]
    manifest = read_json(checked(archive / "nrt_source_manifest.json", pins["nrt_source_manifest.json"]))
    with xr.open_dataset(checked(archive / "nrt_sic_cube.nc", pins["nrt_sic_cube.nc"]), engine="h5netcdf") as cube:
        days, _, sources = cached_vintages(cube, manifest)
        values = cube.sic.values
    splits = chronological_splits(days)
    cutoff = datetime.fromisoformat(splits["test"]["start"]).replace(tzinfo=UTC)
    leads = {}
    for lead in LEADS:
        reference = calibration["sic"]["by_lead_hours"][str(lead)]
        train = forecast_cases(splits["validation"]["issue_dates"], days, sources, lead)
        fit = as_of_cases(train, sources, cutoff)
        test = forecast_cases(splits["test"]["issue_dates"], days, sources, lead)
        for cases, key in ((fit, "as_of_calibration_cases"), (test, "held_out_cases")):
            derived = [(c.issue.isoformat(), days[c.input_index].isoformat(), days[c.target_index].isoformat())
                       for c in cases]
            if derived != [(r["issued_at"], r["input_day"], r["target_day"]) for r in reference[key]]:
                raise ValueError("The archived calibration fit or test issues do not match the as-of split.")
        predicted = values[[c.input_index for c in test]]
        actual = values[[c.target_index for c in test]]
        regimes = sic_regime(predicted)
        errors = actual - predicted
        metrics = {name: sample_metrics(errors[regimes == i]) for i, name in enumerate(SIC_REGIME_NAMES)}
        levels = {}
        for nominal in LEVELS:
            frozen = reference["levels"][str(round(100 * nominal))]
            scores: dict[str, list[float]] = {}
            for method in METHODS:
                params = frozen[method]["fit"]
                radius = params.get("radius")
                if radius is None:
                    by_regime = np.array([params["radii"][name]["radius"] for name in SIC_REGIME_NAMES])
                    radius = np.where(regimes >= 0, by_regime[regimes.clip(min=0)], np.nan)
                lower, upper = np.maximum(predicted - radius, 0), np.minimum(predicted + radius, 1)
                issue_stats = [interval_diagnostics(actual[i:i+1], lower[i:i+1], upper[i:i+1], nominal)
                               for i in range(len(test))]
                expected_counts = np.isfinite(errors).sum(axis=(1, 2)).tolist()
                if [s["n"] for s in issue_stats] != expected_counts or min(expected_counts) == 0:
                    raise ValueError("Methods require a common verified mask at each issue.")
                scores[method] = [s["mean_interval_score"] for s in issue_stats]
                pooled = np.average(scores[method], weights=expected_counts)
                if not isclose(pooled, frozen[method]["overall"]["mean_interval_score"], rel_tol=1e-6):
                    raise ValueError(f"Per-issue scores do not reproduce the published {method} score.")
            levels[str(round(100 * nominal))] = {
                "per_issue_scores": scores, "mean_score_by_method": {m: mean(a) for m, a in scores.items()},
                "difference_vs_as_of_pool": {m: paired_difference(scores[m], scores["as_of_pool"]) for m in METHODS[1:]},
            }
        leads[lead] = {"issue_order": [c.issue.isoformat() for c in test], "calibration_cases": len(fit),
                       "persistence_errors": sample_metrics(errors), "errors_by_issued_sic_regime": metrics,
                       "levels": levels}
    return {"mode": Mode.REALISTIC, "frozen_calibration_sha256": sha256(fit_file), "by_lead_hours": leads,
            "calibration_cutoff": cutoff.isoformat()}


def drift_contrasts(archive: Path) -> dict:
    reference = read_json(archive / "prescribed_iceberg_metrics.json")
    path = archive / "prescribed_iceberg_cases.csv"
    cases = pd.read_csv(checked(path, reference["output_digests"][path.name]))
    test = cases[cases.split == "test"]
    if test.duplicated(["iceberg_id", "observation_day", "lead_hours"]).any():
        raise ValueError("A drift verification endpoint occurs more than once.")
    leads = {}
    for lead, group in test.groupby("lead_hours"):
        baseline = group.constant_velocity_error_km.to_list()
        differences = {m: paired_difference(group[f"{m}_error_km"].to_list(), baseline) for m in MODELS}
        fde = {m: float(group[f"{m}_error_km"].mean()) for m in MODELS}
        frozen = reference["matched_iceberg_by_lead_hours"][str(lead)]
        if any(not isclose(v, frozen["models"][m]["fde_km"], abs_tol=1e-9) for m, v in fde.items()):
            raise ValueError("Common-endpoint means differ from the frozen drift benchmark.")
        per_berg = {b: paired_difference(g.wind_current_error_km.to_list(), g.constant_velocity_error_km.to_list())
                    for b, g in group.groupby("iceberg_id")}
        leads[int(lead)] = {"mean_fde_km": fde, "difference_vs_velocity_km": differences,
                            "wind_current_difference_by_berg_km": per_berg,
                            "endpoint_differences_km": [
                                {"berg": r.iceberg_id, "origin_day": r.observation_day, "target_day": r.target_day,
                                 "wind_current_minus_velocity": r.wind_current_error_km - r.constant_velocity_error_km}
                                for r in group.itertuples()]}
    return {"mode": Mode.PRESCRIBED, "case_sha256": sha256(path), "by_lead_hours": leads,
            "complete_test_episodes": reference["complete_test_episodes"],
            "complete_episode_ade_km": reference["complete_episode_ade_km"]}


def forecast_contrasts(root: Path = ROOT) -> dict:
    archive = root / "data/archive"
    return {"protocol": "historical-forecast-contrasts-v1",
            "protocol_sha256": sha256(root / "docs/SCIENTIFIC_VALIDATION_PROTOCOL.md"),
            "sic": sic_contrasts(archive, root / "data/evaluation/phase3/forecast_calibration.json"),
            "iceberg": drift_contrasts(archive)}
