"""Verification of as-of SIC forecasts and separately labelled historical diagnostics."""

import argparse
import json
import platform
from datetime import UTC, date, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import xarray as xr
from pyproj import Geod, Transformer

from polaris.calibration import (
    SIC_REGIME_NAMES,
    interval_diagnostics,
    issue_radius,
    regime_radii,
    sic_regime,
)
from polaris.data import ROOT, SourceTime, chronological_splits, config, sha256, write_json
from polaris.evaluate import sample_metrics
from polaris.forecast import empirical_radius
from polaris.forecast_calibration import ForecastCase, as_of_cases
from polaris.historical_drift import WINDAGE, Field, UnsupportedForcing, geodesic_error, summarized
from polaris.issued_sic import choose_record
from polaris.scenarios import FIT_BLOCK_SPAN, LEADS, build, simulated_environment
from polaris.seaice_ml import HISTORY, HORIZONS, TemporalCNN, archive_inputs, cases
from scripts.prepare_verification_sic import OUT

ARCH = ROOT / "data/archive"
STRICT = "STRICT HISTORICAL REPLAY"
RETRO = "RETROSPECTIVE HINDCAST"
CFG = config("historical_forecast_verification")


def matched(issue_days, days, sources, lead, cutoff):
    if lead not in HORIZONS:
        raise ValueError("Unsupported daily horizon")
    if len(set(days)) != len(days) or len(sources) != len(days):
        raise ValueError("Verification dates must be unique and aligned to their source vintages")
    index = {d: i for i, d in enumerate(days)}
    found, excluded = [], []
    for d in issue_days:
        issue = datetime.fromisoformat(d).replace(tzinfo=UTC)
        origin = choose_record(sources, issue)
        target = index.get(issue.date() + timedelta(hours=lead))
        if (
            origin is None
            or target is None
            or sources[target].valid_at.date() != days[target]
            or not issue < sources[target].valid_at <= cutoff
            or sources[target].available_at is None
            or sources[target].available_at > cutoff
        ):
            excluded.append(d)
        else:
            found.append(ForecastCase(issue, origin, target))
    return found, excluded


def point(pred, truth):
    error = pred - truth
    valid = error[np.isfinite(error)]
    return {**sample_metrics(error), "bias": float(valid.mean()) if valid.size else None}


def interval(truth, lo, hi, level):
    if not np.isfinite(truth + lo + hi).any():
        return {"n": 0, "coverage": None, "mean_width": None, "mean_interval_score": None}
    result = interval_diagnostics(truth, lo, hi, level)
    return {k: result[k] for k in ("n", "coverage", "mean_width", "mean_interval_score")}


def ensemble_crps(members, truth):
    """Empirical CRPS on complete ensembles, with ensemble members on axis zero."""
    if len(members) < 2 or members.shape[1:] != truth.shape:
        raise ValueError("Expected an ensemble aligned with the truth grid")
    n = len(members)
    weights = (2 * np.arange(1, n + 1) - n - 1).reshape((n,) + (1,) * truth.ndim)
    spread = (np.sort(members, axis=0) * weights).sum(axis=0) / n**2
    return np.abs(members - truth).mean(axis=0) - spread


def synthetic_scores():
    settings = config("evaluation")["synthetic"]
    start, end = settings["test_block_span"]
    if start < FIT_BLOCK_SPAN[1]:
        raise ValueError("Simulation evaluation overlaps fitting blocks")
    sample = build(seed=settings["scenario_seed"], members=settings["members"])
    truth = simulated_environment(np.arange(start, end), sample.case)[0]
    scores = {}
    for hour in (24, 48, 72):
        idx = list(LEADS).index(hour)
        scores[hour] = float(np.nanmean([ensemble_crps(sample.sic[:, idx], t[idx]) for t in truth]))
    return {
        "category": "SYNTHETIC / SIMULATION",
        "historical_cases": 0,
        "truth_realizations": len(truth),
        "conditional_on_one_issue": True,
        "sic_ensemble_crps": scores,
    }


def retrospective(out):
    torch.set_num_threads(2)
    sic, indices = archive_inputs(ARCH)
    with xr.open_dataset(ARCH / "feature_cube.nc", engine="h5netcdf") as cube:
        sic = np.where(cube.sic_qa.values == 0, sic, np.nan)
    x, y, valid = cases(sic, indices["test"])
    m = TemporalCNN()
    m.load_state_dict(torch.load(ARCH / "sic_temporal_cnn.pt", map_location="cpu", weights_only=True))
    m.eval()
    with torch.no_grad():
        forecast = m(x).numpy()
    actual = np.where(valid.numpy(), y.numpy(), np.nan)
    base = x[:, HISTORY - 1].numpy()
    np.savez_compressed(
        out / "cnn_cases.npz",
        truth=actual,
        cnn=forecast,
        persistence=base,
        archive_day_index=indices["test"],
    )
    cnn = {
        h: {"cnn": point(forecast[:, i], actual[:, i]), "persistence": point(base, actual[:, i])}
        for i, h in enumerate(HORIZONS)
    }
    # These endpoints are dates only. Geodesic distances describe the old calendar-day benchmark.
    tracks = pd.read_csv(ARCH / "prescribed_iceberg_cases.csv").query("split == 'test'").copy()
    project = Transformer.from_crs(3031, 4326, always_xy=True)
    truth = project.transform(tracks.actual_end_x_m.values, tracks.actual_end_y_m.values)
    geod = Geod(ellps="WGS84")
    models = ["position_persistence", "constant_velocity", "current_only", "wind_current"]
    for model in models:
        xy = project.transform(tracks[model + "_end_x_m"].values, tracks[model + "_end_y_m"].values)
        tracks[model + "_geodesic_km"] = geod.inv(*xy, *truth)[2] / 1000
    with xr.open_dataset(ARCH / "prescribed_forcing.nc", engine="h5netcdf") as forcing:
        wind_field = Field(forcing)
    # Remove the current contribution, preserving the common forcing support mask.
    wind_field.data[..., 2:] = np.where(np.isfinite(wind_field.data[..., 2:]), 0.0, np.nan)
    wind_errors = []
    for row in tracks.itertuples():
        position = np.array([row.initial_x_m, row.initial_y_m])
        day = pd.Timestamp(row.observation_day)
        try:
            for step in range(row.lead_hours // 24):
                position = wind_field.step(position, day + pd.Timedelta(days=step), WINDAGE)
        except UnsupportedForcing:
            wind_errors.append(np.nan)
            continue
        wind_errors.append(geodesic_error(position, np.array([row.actual_end_x_m, row.actual_end_y_m])))
    tracks["wind_only_geodesic_km"] = wind_errors
    tracks["category"] = RETRO
    tracks.to_csv(out / "dated_drift.csv", index=False)
    return {
        "category": RETRO,
        "cnn_test_issues": len(indices["test"]),
        "sic": cnn,
        "dated_radial_regions": summarized(pd.read_csv(ARCH / "prescribed_iceberg_cases.csv")),
        "wind_common_subset": {
            int(h): {
                "pairs": len(g.dropna(subset=["wind_only_geodesic_km"])),
                **{
                    m: point(g.loc[g.wind_only_geodesic_km.notna(), m + "_geodesic_km"].values, 0)["mae"]
                    for m in [*models, "wind_only"]
                },
            }
            for h, g in tracks.groupby("lead_hours")
        },
        "dated_endpoint_distance_km": {
            int(h): {
                "endpoints": len(g),
                "bergs": g.iceberg_id.nunique(),
                **{m: float(g[m + "_geodesic_km"].mean()) for m in models},
            }
            for h, g in tracks.groupby("lead_hours")
        },
    }


def verify(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    inputs = json.loads((OUT / "inputs.json").read_text())
    if sha256(OUT / "inputs.npz") != inputs["cube_sha256"]:
        raise ValueError("Changed verification inputs")
    with np.load(OUT / "inputs.npz") as f:
        values = f["sic"]
    days = [date.fromisoformat(r["day"]) for r in inputs["records"]]
    sources = [
        SourceTime(
            datetime.fromisoformat(r["end"]),
            datetime.fromisoformat(r["available"]) if r["available"] else None,
            "observation",
        )
        for r in inputs["records"]
    ]
    split = chronological_splits([d for d in days if d <= date(2026, 11, 4)])
    fit_cut = datetime.fromisoformat(split["test"]["start"]).replace(tzinfo=UTC)
    archive_cut = datetime.fromisoformat(CFG["retrieval_cutoff_utc"])
    schedule = {
        "archived_test": split["test"]["issue_dates"],
        "forward_holdout": [str(d.date()) for d in pd.date_range(*CFG["holdout_issues_utc"])],
    }
    report, rows, fits, grids = {}, [], {}, {}
    for h in CFG["leads_hours"]:
        fit, _ = matched(split["validation"]["issue_dates"], days, sources, h, fit_cut)
        if as_of_cases(fit, sources, fit_cut) != fit:
            raise ValueError("Calibration target release after cutoff")
        cp = values[[c.input_index for c in fit]]
        ce = values[[c.target_index for c in fit]] - cp
        params = {}
        for level in CFG["levels"]:
            block, _ = issue_radius(ce, level)
            if block is None:
                raise ValueError("No supported calibration blocks")
            params[level] = {
                "pooled": empirical_radius(ce, level),
                "issue_block": block,
                "regime_block": regime_radii(cp, ce, level, block),
            }
        fits[h] = {
            "parameters": params,
            "issues": [c.issue.isoformat() for c in fit],
            "target_releases": [sources[c.target_index].available_at.isoformat() for c in fit],
        }
        for period, issue_days in schedule.items():
            test, excluded = matched(issue_days, days, sources, h, archive_cut)
            key = f"{period}_{h}"
            if not test:
                report[key] = {"status": "NOT EVALUABLE", "excluded": excluded}
                continue
            pred = values[[c.input_index for c in test]]
            truth = values[[c.target_index for c in test]]
            regimes = sic_regime(pred)
            grids[key + "_prediction"], grids[key + "_truth"] = pred, truth
            summary = {
                "category": STRICT,
                "issues": len(test),
                "excluded": excluded,
                "point": point(pred, truth),
                "by_regime": {
                    n: point(pred[regimes == i], truth[regimes == i])
                    for i, n in enumerate(SIC_REGIME_NAMES)
                },
                "intervals": {},
            }
            for level, methods in params.items():
                summary["intervals"][level] = {}
                for method, r in methods.items():
                    radius = (
                        np.array([r[n]["radius"] for n in SIC_REGIME_NAMES])[regimes.clip(min=0)]
                        if isinstance(r, dict)
                        else r
                    )
                    lo, hi = np.maximum(0, pred - radius), np.minimum(1, pred + radius)
                    all_cells = interval(truth, lo, hi, level)
                    by_regime = {
                        n: interval(np.where(regimes == i, truth, np.nan), lo, hi, level)
                        for i, n in enumerate(SIC_REGIME_NAMES)
                    }
                    blocks: dict[int, list[float]] = {}
                    for i, c in enumerate(test):
                        metrics = interval(truth[i : i + 1], lo[i : i + 1], hi[i : i + 1], level)
                        block_id = (c.issue.date() - date.fromisoformat(issue_days[0])).days // 7
                        if metrics["n"]:
                            blocks.setdefault(block_id, []).append(metrics["mean_interval_score"])
                        rows.append(
                            {
                                "category": STRICT,
                                "period": period,
                                "hours": h,
                                "issue": c.issue.isoformat(),
                                "input": str(days[c.input_index]),
                                "available": sources[c.input_index].available_at.isoformat(),
                                "target": str(days[c.target_index]),
                                "nominal": level,
                                "method": method,
                                **point(pred[i], truth[i]),
                                **metrics,
                            }
                        )
                    summary["intervals"][level][method] = {
                        **all_cells,
                        "regimes": by_regime,
                        "seven_issue_block_mean_scores": [float(np.mean(v)) for v in blocks.values()],
                    }
            report[key] = summary
    np.savez_compressed(out / "strict_cases.npz", **grids)
    pd.DataFrame(rows).to_csv(out / "per_issue.csv", index=False)
    write_json(out / "fits.json", fits)
    ledger_path = ROOT / "data/evaluation/scientific_validation/environmental_matching/cases.json"
    census_path = ROOT / "data/evaluation/scientific_validation/berg_census/summary.json"
    ledger = json.loads(ledger_path.read_text())
    census = json.loads(census_path.read_text())
    exact = []
    for h in (24, 48, 72):
        pairs = [r for r in ledger if r["nominal_hours"] == h]
        row = {
            "hours": h,
            "date_pairs": len(pairs),
            "ids": len({r["berg"] for r in pairs}),
            "strict_joint": sum(r["strict"] for r in pairs),
            "retrospective_joint": sum(r["exact_retrospective"] for r in pairs),
            "exact_trajectory_strict": census["strict_by_lead"][str(h)],
            "exact_trajectory_retrospective": census["exact_retrospective_by_lead"][str(h)],
        }
        if any(
            row[k]
            for k in (
                "strict_joint",
                "retrospective_joint",
                "exact_trajectory_strict",
                "exact_trajectory_retrospective",
            )
        ):
            raise ValueError("New time-qualified iceberg cases require prediction and verification")
        exact.append(dict(row, status="NOT EVALUABLE"))
    write_json(
        out / "metrics.json",
        {
            "strict_sic": report,
            "historical_baselines": retrospective(out),
            "exact_drift": exact,
            "synthetic": synthetic_scores(),
        },
    )
    paths = [
        ROOT / "configs/historical_forecast_verification.json",
        ROOT / "configs/evaluation.json",
        OUT / "inputs.json",
        OUT / "inputs.npz",
        ARCH / "prescribed_forcing.nc",
        ARCH / "split_manifest.json",
        ARCH / "feature_cube.nc",
        ARCH / "sic_temporal_cnn.pt",
        ARCH / "prescribed_iceberg_cases.csv",
        ROOT / "data/evaluation/scientific_validation/environmental_matching/cases.json",
        ROOT / "data/evaluation/scientific_validation/berg_census/summary.json",
    ]
    write_json(
        out / "verification_manifest.json",
        {
            "version": 1,
            "python": platform.python_version(),
            "versions": {
                p: version(p) for p in ("numpy", "pandas", "torch", "pyproj", "xarray", "h5netcdf")
            },
            "inputs": {str(p.relative_to(ROOT)): sha256(p) for p in paths},
            "splits": split,
            "fit_cutoff": fit_cut.isoformat(),
            "crps": "Not evaluable: interval radii do not specify a predictive CDF.",
        },
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    print(list(verify(parser.parse_args().output)))
