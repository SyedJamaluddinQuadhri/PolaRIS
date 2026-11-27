"""Held-out retrospective forecast metrics and controlled synthetic route ablations."""

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
import xarray as xr
from scipy.spatial.distance import cdist, pdist

from polaris.data import ROOT, Mode, config, write_json
from polaris.decision import evaluate
from polaris.forecast import (
    calibration_metrics,
    constant_velocity,
    empirical_radius,
    masked_ssim,
    persistence,
)
from polaris.hazard import VESSELS, HazardField, VesselProfile, field
from polaris.routing import Q, Route, RouteGraph, cvar, optimize
from polaris.scenarios import (
    FIT_BLOCK_SPAN,
    ISSUE,
    LEADS,
    REGION,
    ScenarioSet,
    build,
    simulated_environment,
)
from polaris.voi import evaluate_strategies

DEMO_OUTPUT = ROOT / "data" / "evaluation" / "demo"


def sample_metrics(error: np.ndarray) -> dict:
    valid = error[np.isfinite(error)]
    return {"n": int(valid.size), "mae": float(np.abs(valid).mean()) if valid.size else None,
            "rmse": float(np.sqrt(np.square(valid).mean())) if valid.size else None}


def historical_report(archive: Path, output: Path | None = None) -> dict:
    splits = json.loads((archive / "split_manifest.json").read_text())
    target = output if output is not None else archive
    target.mkdir(parents=True, exist_ok=True)
    with xr.open_dataset(archive / "feature_cube.nc", engine="h5netcdf") as cube:
        dates = {str(day)[:10]: i for i, day in enumerate(cube.time.values)}
        sic = cube.feature_cube.sel(feature="sic").values.astype(float)
    sic_results = {}
    mae_maps = []
    for lead in (24, 72, 168):
        items = {}
        for key in ("validation", "test"):
            indices = [dates[d] for d in splits[key]["issue_dates"]]
            prediction = np.stack([persistence(sic[i], np.array([lead]))[0] for i in indices])
            items[key] = (sic[np.asarray(indices) + lead // 24], prediction)
        actual, prediction = items["test"]
        error = actual - prediction
        result = sample_metrics(error)
        result["issue_count"] = len(actual)
        result["ssim"] = masked_ssim(actual, prediction)
        summed = np.nansum(np.abs(error), axis=0)
        count = np.isfinite(error).sum(axis=0)
        mae_maps.append(np.divide(summed, count, out=np.full_like(summed, np.nan), where=count > 0))
        validation = items["validation"][0] - items["validation"][1]
        for coverage in (.8, .95):
            radius = empirical_radius(validation, coverage)
            result[f"interval_{int(coverage * 100)}"] = {
                "validation_radius": radius,
                **calibration_metrics(actual, np.maximum(0, prediction - radius),
                                      np.minimum(1, prediction + radius), coverage),
            }
        sic_results[str(lead)] = result

    frame = pd.read_csv(archive / "iceberg_tracks.csv", parse_dates=["observation_date"])
    frame = frame[frame.observation_quality != "implausible_jump"]
    drift_errors: dict[str, dict[int, list[float]]] = {
        name: {24: [], 48: [], 72: [], 168: []} for name in ("validation", "test")
    }
    ade_episodes = []
    for key, results in drift_errors.items():
        issues = set(splits[key]["issue_dates"])
        for _, track in frame.groupby("iceberg_id"):
            positions = track[["x_m", "y_m"]].to_numpy()
            date_values = pd.DatetimeIndex(track.observation_date)
            exact = {day: i for i, day in enumerate(date_values)}
            for i, report_day in enumerate(date_values):
                if i < 1 or report_day.date().isoformat() not in issues:
                    continue
                gap = (report_day - date_values[i - 1]).total_seconds() / 3600
                try:
                    prediction = constant_velocity(positions[i - 1:i + 1], np.array([-gap, 0]),
                                                   np.array([24, 48, 72, 168]), max_gap_hours=192)
                except ValueError:
                    continue
                episode = []
                for lead, estimate in zip((24, 48, 72, 168), prediction):
                    truth = exact.get(report_day + pd.Timedelta(hours=lead))
                    if truth is not None:
                        error_km = float(np.linalg.norm(estimate - positions[truth]) / 1000)
                        results[lead].append(error_km)
                        if lead <= 72:
                            episode.append(error_km)
                if key == "test" and len(episode) == 3:
                    ade_episodes.append(float(np.mean(episode)))
    drift: dict[str, dict] = {}
    for lead, errors in drift_errors["test"].items():
        training = np.array(drift_errors["validation"][lead])
        drift[str(lead)] = {"n": len(errors), "fitting_n": int(training.size),
                            "fde_km": float(np.mean(errors)) if errors else None}
        for coverage in (.8, .95):
            radius_km = empirical_radius(training, coverage) if training.size else None
            achieved = (float((np.asarray(errors) <= radius_km).mean())
                        if radius_km is not None and errors else None)
            drift[str(lead)][f"region_{int(coverage * 100)}"] = {
                "radius_km": radius_km,
                "test_coverage": achieved,
                "absolute_coverage_error": abs(achieved - coverage) if achieved is not None else None,
            }
    report = {
        "mode": Mode.ARCHIVAL.value,
        "models": {"sea_ice": "SIC-0 persistence", "iceberg": "IB-0 constant velocity"},
        "sic_by_lead_hours": sic_results,
        "iceberg_by_lead_hours": drift,
        "iceberg_ade_km": float(np.mean(ade_episodes)) if ade_episodes else None,
        "iceberg_ade_complete_episodes": len(ade_episodes),
        "iceberg_support": "Exact subsequent USNIC reports only; no filled dates. Includes 168 h as a cadence-aligned diagnostic.",
        "calibration": "Empirical validation quantiles without coverage guarantees. Pixel samples depend spatially.",
        "limitations": ["Reprocessed final CDR and delayed archive publication.",
                        "No verified historical issue-time input archive.",
                        "No environmental forcing for held-out physics drift.",
                        "One regional season; no route validation on real observations."],
        "split_manifest": {k: {"start": v["start"], "target_end": v["target_end"],
                               "issue_count": len(v["issue_dates"])} for k, v in splits.items()},
    }
    with xr.open_dataset(archive / "feature_cube.nc", engine="h5netcdf") as cube:
        xr.Dataset({"mae": (("lead_hours", "y", "x"), np.asarray(mae_maps))},
                   coords={"lead_hours": [24, 72, 168], "y": cube.y.values, "x": cube.x.values},
                   attrs={"crs": "EPSG:3031", "mode": Mode.ARCHIVAL.value}).to_netcdf(
            target / "sic_test_mae.nc", engine="h5netcdf")
    write_json(target / "baseline_metrics.json", report)
    return report


def realize(route: Route, grid) -> tuple[float, bool]:
    graph = RouteGraph(grid)
    edges = tuple(zip(route.path, route.path[1:]))
    return (
        sum(float(graph.edge_loss(state, dest)[0]) for state, dest in edges),
        any(not graph.timed_edge_is_feasible(state, dest) for state, dest in edges),
    )


def feature_pairs(sic: np.ndarray, iceberg: np.ndarray) -> np.ndarray:
    return np.column_stack([sic[:, -1, 7, 13] / .10, (iceberg[:, -1, 1] - 1_000_000) / 30_000])


def ensemble_metrics(scenarios: np.ndarray, truth: np.ndarray) -> dict:
    energy = cdist(truth, scenarios).mean(axis=1) - pdist(scenarios).sum() / len(scenarios)**2
    # Variogram p=0.5 on two explicitly scaled target features.
    delta = abs(scenarios[:, 0] - scenarios[:, 1]) ** .5
    truth_delta = abs(truth[:, 0] - truth[:, 1]) ** .5
    return {
        "energy_score": float(energy.mean()),
        "variogram_score": float(np.mean((truth_delta - delta.mean()) ** 2)),
        "forecast_correlation": float(np.corrcoef(scenarios.T)[0, 1]),
        "truth_correlation": float(np.corrcoef(truth.T)[0, 1]),
    }


def synthetic_truths(standard: ScenarioSet, vessel: VesselProfile, test_span: tuple[int, int]
                     ) -> tuple[tuple[np.ndarray, ...], list[HazardField]]:
    truth_arrays = simulated_environment(np.arange(*test_span), standard.case)
    grids = [
        field(replace(standard, member_ids=(f"truth:{i}",), sic=sic[None], iceberg_m=berg[None],
                      wind_m_s=wind[None], current_m_s=current[None]), vessel)
        for i, (sic, berg, wind, current) in enumerate(zip(*truth_arrays, strict=True))
    ]
    return truth_arrays, grids


def synthetic_report(output: Path | None = None, settings: dict | None = None) -> dict:
    settings = settings if settings is not None else config("evaluation")["synthetic"]
    vessel = VESSELS["research"]
    depart = ISSUE + timedelta(hours=settings["departure_lead_hours"])
    start, goal = tuple(REGION["start"]), tuple(REGION["goal"])
    test_start, test_end = settings["test_block_span"]
    if tuple(settings["fit_block_span"]) != FIT_BLOCK_SPAN or test_start < FIT_BLOCK_SPAN[1]:
        raise ValueError("Synthetic verification requires a test span disjoint from the fitted blocks.")
    scenario_args = {"seed": settings["scenario_seed"], "members": settings["members"]}
    standard = build(**scenario_args)
    truth_arrays, truths = synthetic_truths(standard, vessel, (test_start, test_end))
    truth_features = feature_pairs(*truth_arrays[:2])
    variants = {}
    paths = {}
    paired_losses = {}
    for label, method, strict in (("B0", "deterministic", False), ("B1", "independent", False),
                                  ("B2", "coupled", False), ("B3", "coupled", True)):
        scenarios = build("initial", method, **scenario_args)
        grid = field(scenarios, vessel)
        baseline = optimize(grid, start, goal, depart, strict, static=label == "B0")["balanced"]
        paths[label] = baseline
        realized, violations = zip(*(realize(baseline, truth) for truth in truths))
        paired_losses[label] = np.asarray(realized)
        withheld_grid = field(build("withheld", method, **scenario_args), vessel)
        withheld = optimize(withheld_grid, start, goal, depart, strict, static=label == "B0").get("balanced")
        withheld_through_missing = bool(withheld and "SIC_MISSING" in withheld.warnings)
        variants[label] = {
            "pairing": method, "quality_gate": strict,
            "distance_km": baseline.distance, "eta_hours": baseline.eta, "fuel_index": baseline.fuel,
            "forecast_expected_exposure": float(baseline.loss.mean()),
            "forecast_tail_exposure": cvar(baseline.loss, Q),
            "mean_realized_exposure": float(np.mean(realized)),
            "realized_tail_exposure": cvar(np.asarray(realized), Q),
            "realized_constraint_violation_rate": float(np.mean(violations)),
            "withheld_sic_intersects_selected_path": withheld_through_missing,
            "abstained_withheld": withheld is None,
            "would_recommend_unsupported_route_under_policy": withheld_through_missing and not strict,
        }
        if label in ("B1", "B2"):
            variants[label]["multivariate"] = ensemble_metrics(
                feature_pairs(scenarios.sic, scenarios.iceberg_m), truth_features,
            )

    seed = np.random.default_rng(settings["resampling_seed"])
    delta = paired_losses["B2"] - paired_losses["B1"]
    samples = seed.choice(delta, size=(settings["bootstrap_replicates"], len(delta)), replace=True).mean(axis=1)
    paired = {"B2_minus_B1_mean": float(delta.mean()),
              "bootstrap_95_interval": np.quantile(samples, [.025, .975]).tolist(),
              "interprets": "Conditional synthetic realization variation for one corridor and issue."}
    normal = field(standard, vessel)
    voi_routes = list({r.path: r for r in optimize(normal, start, goal, depart).values()}.values())
    voi_realized = np.array([[realize(r, truth)[0] for truth in truths] for r in voi_routes])
    replan = []
    for policy in ("hysteresis", "threshold-only", "always"):
        for case in ("initial", "update", "withheld", "stale"):
            updated = field(build(case, **scenario_args), vessel)
            before = perf_counter()
            trace, _ = evaluate(paths["B3"], normal, updated, "balanced", policy, explain=False)
            replan.append({"policy": policy, "case": case, "triggered": trace["triggered"],
                           "switched": trace["switched"], "decision": trace["decision"],
                           "conditions": trace["trigger_conditions"], "runtime_ms": round(1000 * (perf_counter() - before), 1)})
    ensemble_coverage: dict[str, dict] = {}
    for lead in (24, 48, 72):
        idx = lead // int(LEADS[1])
        center = standard.iceberg_m[:, idx].mean(axis=0)
        truth_position = np.linalg.norm(truth_arrays[1][:, idx] - center, axis=-1) / 1000
        member_distance = np.linalg.norm(standard.iceberg_m[:, idx] - center, axis=-1) / 1000
        ensemble_coverage[str(lead)] = {}
        for nominal in (.80, .95):
            radius = empirical_radius(member_distance, nominal)
            lo, hi = np.quantile(standard.sic[:, idx], [(1 - nominal) / 2, (1 + nominal) / 2], axis=0)
            iceberg_rate = float((truth_position <= radius).mean())
            ensemble_coverage[str(lead)][str(int(nominal * 100))] = {
                "sic": calibration_metrics(truth_arrays[0][:, idx], lo, hi, nominal),
                "iceberg": {"test_coverage": iceberg_rate, "absolute_coverage_error": abs(iceberg_rate - nominal),
                            "radius_km": radius, "n": len(truth_position)},
            }
    report = {
        "mode": Mode.SYNTHETIC.value, "seed": settings["scenario_seed"],
        "dataset_id": standard.dataset_id, "model_version": standard.model_version,
        "scenario_set_id": standard.id, "forecast_issue_time": ISSUE.isoformat(),
        "data_availability_cutoff": ISSUE.isoformat(), "departure_time": depart.isoformat(),
        "fit_issue_blocks": [settings["fit_block_span"][0], settings["fit_block_span"][1] - 1],
        "held_out_issue_blocks": [test_start, test_end - 1],
        "variants": variants, "paired_route_exposure": paired, "replanning_comparison": replan,
        "ensemble_coverage": ensemble_coverage,
        "exploratory_voi": evaluate_strategies(standard, voi_routes, truth_arrays, voi_realized),
        "limitations": ["Synthetic single-region replay with generated conditional dependence.",
                        "Held-out realizations share the same initial demo snapshot.",
                        "No incident-based hazard calibration or historical decision benefit demonstrated."],
    }
    target = output if output is not None else DEMO_OUTPUT
    target.mkdir(parents=True, exist_ok=True)
    write_json(target / "synthetic_metrics.json", report)
    return report
