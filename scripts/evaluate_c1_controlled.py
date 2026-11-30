"""Run the registered C1 episode experiment or freeze its development route menu."""

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from time import perf_counter

import numpy as np

from polaris.coupling_ablation import correlation, select_path
from polaris.data import ROOT, config, sha256, write_json
from polaris.evaluate import realize
from polaris.hazard import VESSELS, field
from polaris.routing import Q, RouteGraph, cvar, route_candidates
from polaris.routing_validation import reference_cvar
from polaris.scenarios import LEADS, build, forcing_environment

SETTINGS = config("c1_controlled")
CONFIG = ROOT / "configs/c1_controlled.json"
OUT = ROOT / "data/evaluation/scientific_validation/c1_controlled"
TOL = 1e-10


def read(path):
    return json.loads(path.read_text())


def seed(key, regime, episode):
    return np.random.default_rng(np.random.SeedSequence([SETTINGS[key], regime, episode]))


def environment(rng, members, rho, case):
    innovation = rng.normal(0, 0.456, size=(4, members, len(LEADS)))
    history = np.zeros_like(innovation)
    for t in range(1, len(LEADS)):
        history[..., t] = 0.89 * history[..., t - 1] + innovation[..., t]
    common, auxiliary, ice_noise, berg_noise = history
    convergence = rho * common + np.sqrt(1 - rho**2) * auxiliary
    return forcing_environment(common, convergence, ice_noise, berg_noise, case)


def template(case):
    return build(case, "deterministic", SETTINGS["development_seed"], SETTINGS["members"])


def pair_worlds(base, arrays, order, spread):
    sic, berg, wind, current = arrays
    if spread != 1:
        mean = sic.mean(axis=0)
        sic = np.clip(mean + spread * (sic - mean), 0, 1)
    ids = tuple(f"{base.case}:controlled:{i}" for i in range(len(sic)))
    b2 = replace(
        base,
        method="coupled",
        member_ids=ids,
        sic=sic,
        iceberg_m=berg,
        wind_m_s=wind,
        current_m_s=current,
        calibration="synthetic-only",
    )
    b1 = replace(
        b2, method="independent", iceberg_m=berg[order], wind_m_s=wind[order], current_m_s=current[order]
    )
    if not same_marginals(b1, b2):
        raise ValueError("Marginal or whole forcing-bundle equivalence failed")
    return {"B0": base, "B1": b1, "B2": b2}


def same_marginals(b1, b2):
    def bundles(world):
        return Counter(
            hashlib.sha256(berg.tobytes() + wind.tobytes() + current.tobytes()).digest()
            for berg, wind, current in zip(
                world.iceberg_m, world.wind_m_s, world.current_m_s, strict=True
            )
        )

    return (
        b1.member_ids == b2.member_ids
        and len(b1.sic) == len(b1.member_ids)
        and np.array_equal(b1.sic, b2.sic, equal_nan=True)
        and bundles(b1) == bundles(b2)
    )


def dependence(world):
    series = {
        "sic": np.nanmean(world.sic[:, -1], axis=(1, 2)),
        "southward_drift": world.iceberg_m[:, 0, 1] - world.iceberg_m[:, -1, 1],
        "north_wind": world.wind_m_s[:, -1, 1],
        "south_current": -world.current_m_s[:, -1, 1],
    }
    return {f"sic__{key}": correlation(series["sic"], series[key]) for key in series if key != "sic"}


def freeze_menu():
    menus = {}
    for corridor in SETTINGS["corridors"]:
        case = corridor["case"]
        base = template(case)
        start, goal = tuple(corridor["start"]), tuple(corridor["goal"])
        depart = base.issue_time + timedelta(hours=corridor["departure_hours"])
        for vessel in SETTINGS["vessels"]:
            paths = set()
            for world in (
                base,
                build(case, "coupled", SETTINGS["development_seed"], SETTINGS["members"]),
            ):
                graph = RouteGraph(field(world, VESSELS[vessel]))
                paths.update(
                    tuple((y, x) for y, x, _ in r.path)
                    for r in route_candidates(graph, start, goal, depart)
                )
            menus[f"{corridor['id']}/{vessel}"] = sorted(paths)
    return {"configuration": sha256(CONFIG), "paths": menus}


def selection_results(worlds, vessel, depart, menu, variants, truth, timing, shared_truth_cache):
    scored = {}
    for method, world in worlds.items():
        begin = perf_counter()
        graph = RouteGraph(field(world, vessel))
        scored[method] = {str(i): graph.replay(cells, depart) for i, cells in enumerate(menu)}
        timing[method].append(perf_counter() - begin)
    b1, b2 = scored["B1"], scored["B2"]
    for key in b1:
        r1, r2 = b1[key], b2[key]
        if (r1 is None) != (r2 is None) or (
            r1 is not None
            and r2 is not None
            and (r1.path != r2.path or abs(r1.loss.mean() - r2.loss.mean()) > TOL)
        ):
            raise ValueError("B1/B2 differ in feasible timing or additive marginal exposure")

    output = {}
    for label, horizon, tail in variants:
        routes = {
            method: {
                k: r for k, r in options.items() if r is not None and LEADS[r.path[-1][2]] <= horizon
            }
            for method, options in scored.items()
        }
        common = set.intersection(*(set(items) for items in routes.values()))
        row = {
            "forecast_feasible_counts": {m: len(items) for m, items in routes.items()},
            "common_candidate_ids": sorted(common),
            "decisions": {},
        }
        output[label] = row
        if not common:
            continue
        for method, options in routes.items():
            begin = perf_counter()
            index, value = select_path(
                {k: options[k] for k in sorted(common)}, vessel.risk_preference, tail
            )
            timing[method].append(perf_counter() - begin)
            route = options[index]
            if route.path not in shared_truth_cache:
                shared_truth_cache[route.path] = realize(route, truth)
            loss, violation = shared_truth_cache[route.path]
            risk = cvar(route.loss, Q)
            if abs(risk - reference_cvar(route.loss, Q)) > TOL:
                raise ValueError("Complete-route CVaR disagrees with independent threshold formula")
            row["decisions"][method] = {
                "candidate": index,
                "timed_path": route.path,
                "objective": value,
                "distance_km": route.distance,
                "eta_hours": route.eta,
                "forecast_cvar": risk,
                "forecast_mean": float(route.loss.mean()),
                "realized_loss": loss,
                "realized_violation": violation,
            }
        r1, r2 = (row["decisions"][m] for m in ("B1", "B2"))
        row["delta"] = r1["realized_loss"] - r2["realized_loss"]
        row["same_route"] = r1["timed_path"] == r2["timed_path"]
        if row["same_route"] and abs(row["delta"]) > TOL:
            raise ValueError("The same route and outcome must have the same realized loss")
    return output


def summarize(rows, bootstrap=None):
    comparable = [r for r in rows if r["decisions"]]
    result = {
        "attempts": len(rows),
        "paired": len(comparable),
        "abstentions": len(rows) - len(comparable),
    }
    if not comparable:
        return result
    delta = np.array([r["delta"] for r in comparable])
    totals = {}
    for method in ("B0", "B1", "B2"):
        decisions = [r["decisions"][method] for r in comparable]
        totals[method] = {
            key: float(np.mean([r[key] for r in decisions]))
            for key in (
                "realized_loss",
                "forecast_cvar",
                "distance_km",
                "eta_hours",
                "realized_violation",
            )
        }
        totals[method]["realized_cvar"] = cvar(np.array([r["realized_loss"] for r in decisions]), Q)
    result.update(
        mean_delta=float(delta.mean()),
        median_delta=float(np.median(delta)),
        b2_better=float(np.mean(delta > TOL)),
        b1_better=float(np.mean(delta < -TOL)),
        disagreement=float(np.mean([not r["same_route"] for r in comparable])),
        same_route_different_predicted_cvar=sum(
            r["same_route"]
            and abs(r["decisions"]["B1"]["forecast_cvar"] - r["decisions"]["B2"]["forecast_cvar"]) > TOL
            for r in comparable
        ),
        realized_cvar_delta=totals["B1"]["realized_cvar"] - totals["B2"]["realized_cvar"],
        methods=totals,
    )
    if bootstrap is not None:
        samples = bootstrap.choice(delta, size=(SETTINGS["bootstrap_replicates"], len(delta)))
        result["paired_percentile_95"] = np.quantile(samples.mean(axis=1), [0.025, 0.975]).tolist()
    return result


def study(menu, timing):
    if (
        len(
            {
                SETTINGS[k]
                for k in ("development_seed", "forecast_seed", "truth_seed", "permutation_seed")
            }
        )
        != 4
    ):
        raise ValueError("Development, forecasting, truth and permutation require separate seeds")
    if SETTINGS["cvar_level"] != Q or menu["configuration"] != sha256(CONFIG):
        raise ValueError("Route settings differ from registration")
    phase4a = OUT.parent / "multiseason_extension/results.json"
    counts = OUT.parent / "environmental_matching/counts.json"
    strict_cases = read(counts)["strict"]
    if read(phase4a)["selected"] != "baseline" or strict_cases != 0:
        raise ValueError("Eligibility or calibration changed. Review the registered study assumptions.")

    episodes = []
    for index, (regime, rho) in enumerate(SETTINGS["regimes"].items()):
        for episode in range(SETTINGS["episode_count_per_regime"]):
            order = seed("permutation_seed", index, episode).permutation(SETTINGS["members"])
            row = {
                "regime": regime,
                "episode": episode,
                "rng_spawn_coordinates": [index, episode],
                "permutation": order.tolist(),
                "dependence": {},
                "contrasts": {},
            }
            for corridor_index, corridor in enumerate(SETTINGS["corridors"]):
                case = corridor["case"]
                base = template(case)
                depart = base.issue_time + timedelta(hours=corridor["departure_hours"])
                forecast = environment(
                    seed("forecast_seed", index, episode), SETTINGS["members"], rho, case
                )
                actual = environment(seed("truth_seed", index, episode), 1, rho, case)
                verification = replace(
                    base, sic=actual[0], iceberg_m=actual[1], wind_m_s=actual[2], current_m_s=actual[3]
                )
                for vessel_index, vessel_id in enumerate(SETTINGS["vessels"]):
                    if corridor_index and vessel_index:
                        continue
                    vessel = VESSELS[vessel_id]
                    truth = field(verification, vessel)
                    menu_key = f"{corridor['id']}/{vessel_id}"
                    paths = [tuple(tuple(cell) for cell in p) for p in menu["paths"][menu_key]]
                    cache = {}
                    main = not (corridor_index or vessel_index)
                    prefix = "reference" if main else vessel_id if vessel_index else corridor["id"]
                    for spread in SETTINGS["forecast_sic_spread_factors"] if main else [1.0]:
                        worlds = pair_worlds(base, forecast, order, spread)
                        if main and spread == 1:
                            row["dependence"] = {m: dependence(worlds[m]) for m in ("B1", "B2")}
                            row["marginal_equivalence"] = True
                            variants = [(prefix, 72, 1)]
                            variants += [
                                (f"horizon_{h}", h, 1) for h in SETTINGS["horizons_hours"] if h != 72
                            ]
                            variants += [
                                (f"tail_{t}", 72, t) for t in SETTINGS["tail_multipliers"] if t != 1
                            ]
                        else:
                            variants = [(prefix if spread == 1 else f"spread_{spread}", 72, 1)]
                        row["contrasts"].update(
                            selection_results(
                                worlds, vessel, depart, paths, variants, truth, timing, cache
                            )
                        )
            episodes.append(row)

    summary = {}
    for regime in SETTINGS["regimes"]:
        group = [e for e in episodes if e["regime"] == regime]
        summary[regime] = {}
        for variant in group[0]["contrasts"]:
            rng = (
                np.random.default_rng(SETTINGS["bootstrap_seed"])
                if (regime == "strong" and variant == "reference")
                else None
            )
            summary[regime][variant] = summarize([row["contrasts"][variant] for row in group], rng)
    return {
        "label": SETTINGS["label"],
        "configuration": sha256(CONFIG),
        "eligibility": {"strict": strict_cases, "ledger_sha256": sha256(counts)},
        "phase4a_sha256": sha256(phase4a),
        "episodes": episodes,
        "summary": summary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-menu", action="store_true")
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.freeze_menu:
        write_json(args.output / "candidate_menu.json", freeze_menu())
    else:
        timings: dict[str, list[float]] = {m: [] for m in ("B0", "B1", "B2")}
        menu_path = OUT / "candidate_menu.json"
        report = study(read(menu_path), timings)
        report["candidate_menu_sha256"] = sha256(menu_path)
        write_json(args.output / "results.json", report)
        write_json(
            args.output / "runtime.json",
            {
                m: {
                    "observations": len(samples),
                    "total_seconds": sum(samples),
                    "median_component_ms": float(np.median(samples) * 1000),
                }
                for m, samples in timings.items()
            },
        )
        print(json.dumps(report["summary"]["strong"]["reference"], indent=2))
