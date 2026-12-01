"""Offline paired system comparison on the frozen Phase 8 episode population."""

import argparse
import gzip
import json
import platform
import resource
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from time import perf_counter

import numpy as np

from polaris.data import ROOT, config, sha256, write_json
from polaris.hazard import field
from polaris.routing import RouteGraph, cvar
from polaris.sequential import voyage
from scripts.evaluate_observation_acquisition import OUT as VOI_OUT
from scripts.evaluate_observation_acquisition import Acquisition, service_factory
from scripts.evaluate_sequential import CFG as NAV
from scripts.evaluate_sequential import world

CFG = config("phase8_integrated")
OUT = ROOT / "data/evaluation/scientific_validation/integrated"
# Representation, strict evidence, discretionary reviews, acquisition policy, tail weight.
SYSTEMS = {
    "S0": ("mean", False, "R0", None, 1),
    "S1": ("independent", False, "R0", None, 1),
    "S2": ("coupled", False, "R0", None, 1),
    "S3": ("coupled", True, "R0", None, 1),
    "S4": ("coupled", True, "R1", None, 1),
    "S5": ("coupled", True, "R1", "V5", 1),
    "independent": ("independent", True, "R1", "V5", 1),
    "permissive": ("coupled", False, "R1", "V5", 1),
    "fixed": ("coupled", True, "R0", "V5", 1),
    "tail_zero": ("coupled", True, "R1", "V5", 0),
    "heuristic": ("coupled", True, "R1", "V2", 1),
}


def represent(releases, mode, order, strict):
    output = []
    for r in releases:
        if r.graph is None:
            output.append(r)
            continue
        g = r.graph.grid
        if mode != "coupled":
            s = g.scenario
            changes = {}
            for key in ("sic", "iceberg_m", "current_m_s", "wind_m_s"):
                a = getattr(s, key)
                changes[key] = (
                    a.mean(axis=0, keepdims=True)
                    if mode == "mean"
                    else (a if key == "sic" else a[order])
                )
            s = replace(s, **changes, member_ids=("mean",) if mode == "mean" else s.member_ids)
            g = field(s, g.vessel)
        output.append(replace(r, graph=RouteGraph(g, strict=strict)))
    return output


def audit(trip, releases):
    position = tuple(NAV["start"])
    hour = 0
    origin = datetime.fromisoformat(trip["events"][0]["utc"])
    if origin.utcoffset() != timedelta(0):
        raise ValueError("Voyage must use UTC")
    for event in trip["events"]:
        if tuple(event["position"]) != position or hour != event["hour"] or event["end_hour"] <= hour:
            raise ValueError("Voyage discontinuity")
        if event["forecast_issue"] is not None and not (
            event["forecast_issue"] <= event["forecast_available"] <= hour
        ):
            raise ValueError("Premature forecast")
        available = [r for r in releases if r.issued_hour <= r.available_hour <= hour]
        last = max(available, key=lambda r: r.issued_hour, default=None)
        if (event["forecast_issue"], event["forecast_available"]) != (
            last.issued_hour if last else None,
            last.available_hour if last else None,
        ):
            raise ValueError("Logged forecast disagrees with release schedule")
        if datetime.fromisoformat(event["utc"]) != origin + timedelta(hours=hour):
            raise ValueError("UTC clock disagrees with voyage time")
        dest = tuple(event["next_position"])
        if max(abs(i - j) for i, j in zip(position, dest, strict=True)) > 1:
            raise ValueError("Nonadjacent waypoint")
        position, hour = dest, event["end_hour"]
    if not np.isclose(sum(e["realized_exposure"] for e in trip["events"]), trip["exposure"]):
        raise ValueError("Exposure ledger mismatch")
    if sum(e["switched"] for e in trip["events"]) != trip["switches"]:
        raise ValueError("Switch ledger mismatch")
    if trip["completed"] != (position == tuple(NAV["goal"])) or hour != trip["elapsed_hours"]:
        raise ValueError("Inconsistent voyage termination")


def paired(delta, n):
    groups = np.asarray(delta).reshape(-1, n)
    rng = np.random.default_rng(CFG["bootstrap_seed"])
    draws = rng.integers(n, size=(CFG["bootstrap_draws"], len(groups), n))
    estimates = groups[np.arange(len(groups))[None, :, None], draws].mean(axis=(1, 2))
    return dict(
        mean=float(groups.mean()),
        median=float(np.median(groups)),
        ci95=np.quantile(estimates, [0.025, 0.975]).tolist(),
        better=int((groups > 1e-10).sum()),
        worse=int((groups < -1e-10).sum()),
        tied=int((abs(groups) <= 1e-10).sum()),
    )


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    timings = []
    lock = json.loads((VOI_OUT / "development.json").read_text())
    if sha256(ROOT / "configs/phase7_voi.json") != lock["config_sha256"]:
        raise ValueError("Acquisition configuration mismatch")
    for i, (family, scenario) in enumerate(CFG["families"].items()):
        for j in range(CFG["per_family"]):
            seed = [CFG["heldout_seed"], i, j]
            t0 = perf_counter()
            truth, releases = world(scenario, np.random.SeedSequence(seed))
            setup = perf_counter() - t0
            order = np.random.default_rng([*seed, 800]).permutation(NAV["members"])
            menus = {}
            trips = {}
            for name, (mode, strict, policy, obs, tail) in SYSTEMS.items():
                key = (mode, strict)
                if key not in menus:
                    menus[key] = represent(releases, mode, order, strict)
                clocks = []
                acq = (
                    Acquisition(
                        obs, family, service_factory(truth, seed, family), lock["thresholds"], clocks
                    )
                    if obs
                    else None
                )
                start = perf_counter()
                cache = {"tail_multiplier": tail, "timing": []}
                trip = voyage(
                    policy, menus[key], truth, NAV, 0.035, cache, observation=acq, strict_periodic=strict
                )
                timings.append(
                    dict(
                        family=family,
                        system=name,
                        episode=j,
                        setup_s=setup,
                        voyage_s=perf_counter() - start,
                        search_s=cache["timing"],
                        acquisition_s=clocks,
                    )
                )
                audit(trip, releases)
                trip["observation"] = acq.record if acq else {}
                trip["total"] = (
                    trip["loss"]
                    + trip["observation"].get("cost", 0)
                    + 0.002 * trip["distance_km"]
                    + 0.01 * trip["elapsed_hours"]
                )
                trips[name] = trip
            rows.append(dict(family=family, seed=seed, permutation=order.tolist(), systems=trips))
    packed = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    (out / "voyages.json.gz").write_bytes(gzip.compress(packed, mtime=0))
    table = {}
    pairs = {}
    for name in SYSTEMS:
        ts = [r["systems"][name] for r in rows]
        losses = np.array([t["total"] for t in ts])
        events = Counter(e["status"] for t in ts for e in t["events"])
        pairs[name] = paired(losses - [r["systems"]["S5"]["total"] for r in rows], CFG["per_family"])
        table[name] = dict(
            mean=float(losses.mean()),
            median=float(np.median(losses)),
            p95=float(np.quantile(losses, 0.95)),
            cvar90=cvar(losses, 0.9),
            extreme=int((losses > 10).sum()),
            completed=sum(t["completed"] for t in ts),
            requests=sum(bool(t["observation"].get("request")) for t in ts),
            arrival_hours=float(np.mean([t["elapsed_hours"] for t in ts if t["completed"]])),
            statuses=dict(events),
            **{
                k: sum(t[k] for t in ts)
                for k in (
                    "reviews",
                    "switches",
                    "violations",
                    "exposure",
                    "distance_km",
                    "waiting_hours",
                )
            },
        )
    write_json(
        out / "summary.json",
        dict(
            category=CFG["category"],
            episodes=len(rows),
            systems=table,
            comparator_minus_S5=pairs,
            voyage_sha256=sha256(out / "voyages.json.gz"),
        ),
    )
    write_json(
        out / "runtime.json",
        dict(
            platform=platform.platform(),
            python=platform.python_version(),
            maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            timings=timings,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    run(parser.parse_args().output)
