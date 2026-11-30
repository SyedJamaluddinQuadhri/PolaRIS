"""Offline preregistered PolaRIS sequential simulation."""

import argparse
import json
from collections import Counter
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import numpy as np

from polaris.data import ROOT, config, sha256, write_json
from polaris.hazard import VESSELS, field
from polaris.routing import LEADS, Q, RouteGraph, cvar
from polaris.routing_validation import exact_case
from polaris.sequential import Release, operational_loss, voyage
from scripts.evaluate_c1_controlled import environment, template

CFG = config("phase6_sequential")
CONFIG = ROOT / "configs/phase6_sequential.json"
OUT = ROOT / "data/evaluation/scientific_validation/sequential"
POLICIES = ("R0", "R1", "R2", "R3", "R4")


def world(family, root):
    truth_seed, forecast_seed = root.spawn(2)
    base = template("initial")
    y0, y1, x0, x1 = CFG["crop_yx"]
    area = np.s_[y0:y1, x0:x1]
    vessel = VESSELS[CFG["vessel"]]
    rho = {"near_independent": 0.0, "strong_coupling": 0.9}.get(family, 0.55)
    truth_data = environment(np.random.default_rng(truth_seed), 1, rho, "initial")
    n = CFG["members"]
    forecast_data = environment(np.random.default_rng(forecast_seed), n, rho, "initial")
    ramp = np.clip((LEADS - 4) / 12, 0, 1)
    row, col = np.indices(base.land.shape)
    band = (row == 7) & (col >= 11) & (col <= 13)
    moving = (row[None] == (7 - (LEADS >= 14).astype(int))[:, None, None]) & (col[None] >= 11)
    change = {
        "ice_rise": 0.35 * ramp[:, None, None] * band,
        "ice_fall": 0.30 * (1 - ramp[:, None, None]) * band,
        "moving_edge": 0.28 * ramp[:, None, None] * moving,
        "physical_barrier": 0.84 * ramp[:, None, None] * (col == 12),
        "oscillating": 0.24 * np.sin(LEADS / 2.2)[:, None, None] * band,
        "timeout": 0.37 * ramp[:, None, None] * band,
    }.get(family, 0)

    def adjusted(data, forecast):
        sic, berg, wind, current = data
        sic = np.clip(sic + change, 0, 1)
        berg = berg.copy()
        if family in ("berg_approach", "berg_recede"):
            proximity = ramp if family == "berg_approach" else 1 - ramp
            berg[:, :, 0] += (base.x_m[12] - base.x_m[14]) * proximity
            berg[:, :, 1] -= 53_000 * proximity
        if forecast and family == "forecast_bias":
            berg[:, :, 1] -= 45_000 * ramp
        return sic[..., y0:y1, x0:x1], berg, wind, current

    actual = adjusted(truth_data, False)
    forecast = adjusted(forecast_data, True)
    if family == "speed_reduction":
        vessel = vessel.model_copy(update={"speed_kmh": vessel.speed_kmh * 0.72})
    base = replace(
        base,
        x_m=base.x_m[x0:x1],
        y_m=base.y_m[y0:y1],
        land=base.land[area],
        restricted=base.restricted[area],
        missing=base.missing[area],
        sic_age_h=np.full(base.land[area].shape, 6.0),
        iceberg_age_h=8.0,
        observed_sic=base.observed_sic[area],
        calibration="synthetic-only",
    )

    def snapshot(arrays, time, members, **changes):
        sic, berg, wind, current = arrays
        return RouteGraph(
            field(
                replace(
                    base,
                    id=f"{family}-{time}",
                    issue_time=base.issue_time + timedelta(hours=time),
                    sic=sic,
                    iceberg_m=berg,
                    wind_m_s=wind,
                    current_m_s=current,
                    member_ids=tuple(str(i) for i in range(members)),
                    **changes,
                ),
                vessel,
            )
        )

    truth = snapshot(actual, 0, 1)
    releases = []
    for hour in range(0, CFG["deadline_hours"], CFG["cycle_hours"]):
        if family == "missing_cycle" and 8 <= hour <= 16:
            continue
        if family == "outage" and 8 <= hour <= 16:
            releases.append(Release(hour, hour, None, advisory="cycle_outage"))
            continue
        offset = hour // 2
        arrays = tuple(
            np.pad(
                a[:, offset:], [(0, 0), (0, offset)] + [(0, 0)] * (a.ndim - 2), constant_values=np.nan
            )
            for a in forecast
        )
        sic, berg, wind, current = arrays
        decay = np.exp(-LEADS / 10)
        forecast_mean = sic[:, 0].mean(axis=0)
        available = hour + (6 if family == "late_release" and hour else 0)
        degraded = 8 <= hour <= 16
        missing = base.missing.copy()
        if degraded and family in ("missing_sic", "coverage_gap"):
            missing[:, :] = family == "missing_sic"
            if family == "coverage_gap":
                missing[:2, 2] = True
        old = degraded and family == "stale"
        observed = actual[0][0, offset].copy()
        observed[missing | old] = np.nan
        correction = np.where(np.isfinite(observed), observed - forecast_mean, 0.0)
        if family == "forecast_bias" and hour:
            correction *= -0.5
        sic = np.clip(sic + correction[None, None] * decay[None, :, None, None], 0, 1)
        spread = {"underdispersed": 0.6, "overdispersed": 1.4}.get(family, 1.0)
        if spread != 1.0:
            with np.errstate(invalid="ignore"):
                mean = sic.mean(axis=0, keepdims=True)
                sic = np.clip(mean + spread * (sic - mean), 0, 1)
        graph = snapshot(
            (sic, berg, wind, current),
            hour,
            n,
            observed_sic=np.where(missing, np.nan, base.observed_sic) if old else observed,
            missing=missing,
            sic_age_h=np.full_like(base.sic_age_h, 125.0 if old else 0.0),
            iceberg_age_h=None if degraded and family == "missing_berg" else 8.0,
        )
        releases.append(
            Release(
                hour,
                available,
                graph,
                4 if degraded and family == "timeout" else 0,
                "conflicting_sources" if degraded and family == "conflict" else None,
            )
        )
    return truth, tuple(releases)


def statistics(rows):
    rng = np.random.default_rng(CFG["seeds"]["bootstrap"])
    summaries = {}
    for policy in POLICIES:
        trips = [r["policies"][policy] for r in rows]
        losses = np.asarray([t["loss"] for t in trips])
        arrivals = [t["elapsed_hours"] for t in trips if t["completed"]]
        summaries[policy] = {
            "mean_loss": float(losses.mean()),
            "cvar90": cvar(losses, Q),
            "completed": len(arrivals),
            "mean_arrival_hours": float(np.mean(arrivals)) if arrivals else None,
            **{
                f"mean_{k}": float(np.mean([t[k] for t in trips]))
                for k in (
                    "distance_km",
                    "waiting_hours",
                    "exposure",
                    "reviews",
                    "switches",
                    "violations",
                )
            },
            "switch_distribution": dict(Counter(str(t["switches"]) for t in trips)),
            "statuses": dict(Counter(e["status"] for t in trips for e in t["events"])),
            "switch_hindsight": dict(
                Counter(
                    e["switch_hindsight"] for t in trips for e in t["events"] if "switch_hindsight" in e
                )
            ),
        }
    comparisons = {}
    for policy in POLICIES[:-1]:
        d = np.array([r["policies"][policy]["loss"] - r["policies"]["R4"]["loss"] for r in rows])
        blocks = [np.flatnonzero([r["family"] == name for r in rows]) for name in CFG["families"]]
        sampled = np.concatenate([rng.choice(b, size=(5000, len(b))) for b in blocks if len(b)], axis=1)
        comparisons[policy] = dict(
            mean=float(d.mean()),
            median=float(np.median(d)),
            interval95=np.quantile(d[sampled].mean(axis=1), [0.025, 0.975]).tolist(),
            improved=int((d > 1e-9).sum()),
            worsened=int((d < -1e-9).sum()),
            tied=int((abs(d) <= 1e-9).sum()),
        )
    return summaries, comparisons


def run(stage, out):
    lock_path = out / "development.json"
    if stage == "heldout":
        lock = json.loads(lock_path.read_text())
        if lock["config_sha256"] != sha256(CONFIG):
            raise ValueError("Registration changed")
        margin = lock["selected_margin"]
    rows = []
    timing: list[float] = []
    tuning = {str(m): [] for m in CFG["r4_margins"]}
    for i, family in enumerate(CFG["families"]):
        for j in range(CFG[f"{stage}_per_family"]):
            truth, releases = world(family, np.random.SeedSequence([CFG["seeds"][stage], i, j]))
            cache: dict = {"timing": timing}
            if stage == "development":
                for m in CFG["r4_margins"]:
                    tuning[str(m)].append(voyage("R4", releases, truth, CFG, m, cache)["loss"])
                continue
            rows.append(
                {
                    "episode": f"{i}-{j}",
                    "family": family,
                    "seed_coordinates": [i, j],
                    "releases": [
                        {
                            "issue_h": r.issued_hour,
                            "available_h": r.available_hour,
                            "usable": r.graph is not None,
                            "compute_proxy_hours": r.compute_hours,
                            "advisory": r.advisory,
                            "sic_age_at_issue": float(r.graph.grid.scenario.sic_age_h[0, 0])
                            if r.graph
                            else None,
                            "iceberg_age_at_issue": r.graph.grid.scenario.iceberg_age_h
                            if r.graph
                            else None,
                            "missing_cells": int(r.graph.grid.scenario.missing.sum())
                            if r.graph
                            else None,
                        }
                        for r in releases
                    ],
                    "policies": {p: voyage(p, releases, truth, CFG, margin, cache) for p in POLICIES},
                }
            )
    out.mkdir(parents=True, exist_ok=True)
    if stage == "development":
        selected = min(CFG["r4_margins"], key=lambda m: (np.mean(tuning[str(m)]), abs(m - 0.035)))
        write_json(
            lock_path, dict(selected_margin=selected, losses=tuning, config_sha256=sha256(CONFIG))
        )
        print("Selected", selected)
    else:
        summary, paired = statistics(rows)
        sensitivities = {
            str(cost): {
                p: float(np.mean([operational_loss(r["policies"][p], CFG, cost) for r in rows]))
                for p in POLICIES
            }
            for cost in CFG["switch_cost_sensitivity"]
        }
        spec = config("evidence_routing")["exact_fixtures"][4]
        exact = {
            p: exact_case(spec, strict=p == "strict", evidence_gap=True, start_cell=(2, 1))
            for p in ("physical", "strict")
        }
        write_json(
            out / "results.json",
            dict(
                label=CFG["label"],
                config_sha256=sha256(CONFIG),
                lock_sha256=sha256(lock_path),
                summary=summary,
                paired=paired,
                episodes=rows,
                sensitivity=sensitivities,
                shifted_origin_exact=exact,
            ),
        )
        print(json.dumps(dict(summary=summary, paired=paired), indent=2))
        write_json(
            out / "runtime.json",
            {
                "distinct_searches": len(timing),
                "median_ms": float(1000 * np.median(timing)),
                "p95_ms": float(1000 * np.quantile(timing, 0.95)),
                "max_ms": 1000 * max(timing),
            },
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("development", "heldout"))
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    run(args.stage, args.output)
