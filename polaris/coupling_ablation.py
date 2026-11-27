"""Matched-member synthetic C1 ablation with common candidates and truth blocks."""

from collections import Counter
from dataclasses import replace
from datetime import timedelta
from functools import lru_cache

import numpy as np

from polaris.data import ROOT, sha256
from polaris.evaluate import ensemble_metrics, feature_pairs, realize, synthetic_truths
from polaris.hazard import VESSELS, HazardField, field
from polaris.routing import Cell, Q, Route, RouteGraph, cvar, route_candidates
from polaris.scenarios import FIT_BLOCK_SPAN, LEADS, Case, ScenarioSet, build, fixture

NUMERICAL_TOLERANCE = 1e-10


def matched_marginals(coupled: ScenarioSet, independent: ScenarioSet) -> dict[str, bool]:
    """Confirm fixed SIC/forcing arrays and the complete multiset of iceberg tracks."""
    checks = {key: bool(np.array_equal(getattr(coupled, key), getattr(independent, key), equal_nan=True))
              for key in ("sic", "wind_m_s", "current_m_s")}
    checks["whole_iceberg_trajectories"] = (
        Counter(track.tobytes() for track in coupled.iceberg_m)
        == Counter(track.tobytes() for track in independent.iceberg_m)
    )
    return checks


def pairings(case: Case, seed: int, members: int, extra_seeds: list[int]) -> dict[str, ScenarioSet]:
    coupled = build(case, "coupled", seed, members)
    result = {"B2": coupled, "B1": build(case, "independent", seed, members)}
    for permutation_seed in extra_seeds:
        order = np.random.default_rng(permutation_seed).permutation(members)
        key = f"B1-{permutation_seed}"
        identifier = f"{coupled.id}-repaired-{permutation_seed}"
        result[key] = replace(
            coupled, id=identifier, method="independent", iceberg_m=coupled.iceberg_m[order],
            member_ids=tuple(f"{identifier}:{i:02}" for i in range(members)),
        )
    for label, scenario in result.items():
        if not all(matched_marginals(coupled, scenario).values()):
            raise ValueError(f"Pairing {label} changed a forecast marginal.")
    return result


def correlation(a: np.ndarray, b: np.ndarray) -> float | None:
    a, b = np.asarray(a).ravel(), np.asarray(b).ravel()
    return float(np.corrcoef(a, b)[0, 1]) if a.std() > 1e-12 and b.std() > 1e-12 else None


def dependence_diagnostics(sic: np.ndarray, track: np.ndarray, wind: np.ndarray, current: np.ndarray) -> dict:
    """Cross-member relationships by lead and the serial structure within each field."""
    features = {
        "domain_mean_sic": np.nanmean(sic, axis=(2, 3)),
        "iceberg_north_displacement": track[:, :, 1] - track[:, :1, 1],
        "northward_wind": wind[:, :, 1],
        "northward_current": current[:, :, 1],
    }
    pairs = (
        ("domain_mean_sic", "iceberg_north_displacement"),
        ("domain_mean_sic", "northward_wind"),
        ("domain_mean_sic", "northward_current"),
        ("iceberg_north_displacement", "northward_wind"),
        ("iceberg_north_displacement", "northward_current"),
        ("northward_wind", "northward_current"),
    )
    by_lead = {}
    for hour in (24, 48, 72):
        t = int(np.flatnonzero(LEADS == hour)[0])
        by_lead[str(hour)] = {f"{a}__{b}": correlation(features[a][:, t], features[b][:, t]) for a, b in pairs}

    # An anomaly at one timestamp is compared with its next two-hour anomaly.
    serial = {}
    for name, values in features.items():
        anomaly = values - values.mean(axis=0)
        serial[name] = correlation(anomaly[:, :-1], anomaly[:, 1:])

    # The integrator uses trapezoidal current plus 2% windage. Residual velocity
    # contains the iceberg-specific perturbation and any mismatch from pairing.
    step_seconds = np.diff(LEADS)[None, :, None] * 3600
    track_velocity = np.diff(track, axis=1) / step_seconds
    forcing_velocity = current + .02 * wind
    residual = track_velocity - .5 * (forcing_velocity[:, :-1] + forcing_velocity[:, 1:])
    return {
        "pearson_by_lead_hours": by_lead,
        "two_hour_anomaly_autocorrelation": serial,
        "track_minus_wind_current_velocity_rms_m_s": float(np.sqrt(np.mean(np.sum(residual**2, axis=-1)))),
    }


def exposure_components(route: Route, no_iceberg: RouteGraph) -> dict:
    """Trace the forecast loss vector on fixed timed edges through the additive hazard."""
    baseline = np.sum([no_iceberg.edge_loss(a, b) for a, b in zip(route.path, route.path[1:])], axis=0)
    iceberg = route.loss - baseline
    iceberg = np.where(abs(iceberg) < NUMERICAL_TOLERANCE, 0., iceberg)
    if (iceberg < 0).any():
        raise ValueError("Iceberg exposure must be nonnegative.")
    cov = float(np.mean((baseline - baseline.mean()) * (iceberg - iceberg.mean())))
    return {
        "sic_and_forcing_mean": float(baseline.mean()),
        "iceberg_mean": float(iceberg.mean()),
        "members_with_iceberg_exposure": int(np.count_nonzero(iceberg)),
        "sic_forcing_iceberg_covariance": cov,
        "total_variance": float(route.loss.var()),
        "total_variance_from_components": float(baseline.var() + iceberg.var() + 2 * cov),
    }


def select_path(routes: dict[str, Route], preference: float, tail_multiplier: float) -> tuple[str, float]:
    scores = {
        key: route.score("balanced", preference, tail_multiplier=tail_multiplier) for key, route in routes.items()
    }
    best = min(scores.values())
    chosen = min(key for key, value in scores.items() if value <= best + NUMERICAL_TOLERANCE)
    return chosen, scores[chosen]


def comparison(design: dict, vessel_id: str, scenarios: dict[str, ScenarioSet],
               truths: list[HazardField], tail_multipliers: list[float]) -> dict:
    vessel = VESSELS[vessel_id]
    start: Cell = (design["start"][0], design["start"][1])
    goal: Cell = (design["goal"][0], design["goal"][1])
    coupled = scenarios["B2"]
    depart = coupled.issue_time + timedelta(hours=design["departure_lead_hours"])
    grids = {key: field(scenario, vessel) for key, scenario in scenarios.items()}
    graphs = {key: RouteGraph(grid, strict=False) for key, grid in grids.items()}
    native = {key: route_candidates(graph, start, goal, depart) for key, graph in graphs.items()}
    union = {r.path: r for routes in native.values() for r in routes}
    keys = {path: f"p{i + 1:02}" for i, path in enumerate(sorted(union))}
    scored: dict[str, dict[str, Route]] = {key: {} for key in grids}
    no_iceberg = RouteGraph(field(replace(coupled, assess_icebergs=False), vessel), strict=False)
    path_reports = {}
    for path, path_id in keys.items():
        cells = tuple((y, x) for y, x, _ in path)
        reference_route = union[path]
        realized = [realize(reference_route, truth) for truth in truths]
        truth_losses, violations = zip(*realized, strict=True)
        mean_by_pairing = []
        forecasts = {}
        for name, graph in graphs.items():
            route = graph.replay(cells, depart)
            if route is None or route.path != path:
                raise ValueError(f"Pairing {name} changed feasibility or schedule for {design['id']} {path_id}.")
            scored[name][path_id] = route
            mean_by_pairing.append(float(route.loss.mean()))
            forecasts[name] = {
                "expected_exposure": float(route.loss.mean()), "cvar": cvar(route.loss, Q),
                "exposure_by_member": route.loss.tolist(), "components": exposure_components(route, no_iceberg),
            }
        if np.ptp(mean_by_pairing) > NUMERICAL_TOLERANCE:
            raise ValueError("Pairing altered the mean of fixed-path additive exposure.")
        path_reports[path_id] = {
            "timed_grid_cells": path, "distance_km": reference_route.distance, "eta_hours": reference_route.eta,
            "fuel_index": reference_route.fuel,
            "forecasts": forecasts,
            "realized_mean_exposure": float(np.mean(truth_losses)), "realized_cvar": cvar(np.asarray(truth_losses), Q),
            "realized_constraint_violation_count": sum(violations), "realized_exposure_by_block": truth_losses,
        }

    selections = []
    for multiplier in tail_multipliers:
        if not union:
            break
        selected = {}
        for name, routes in scored.items():
            key, score = select_path(routes, vessel.risk_preference, multiplier)
            native_key = select_path(
                {keys[route.path]: route for route in native[name]}, vessel.risk_preference, multiplier
            )[0] if native[name] else None
            selected[name] = {"path": key, "score": score, "native_candidate_path": native_key}
        selections.append({"tail_weight_multiplier": multiplier, "selected": selected})

    reference = grids["B2"]
    return {
        "design": design, "vessel": vessel.model_dump(), "departure": depart.isoformat(),
        "native_candidates": {name: [keys[route.path] for route in routes] for name, routes in native.items()},
        "maximum_cell_event_frequency_change": {
            name: float(np.nanmax(abs(grid.frequency - reference.frequency))) for name, grid in grids.items()
        },
        "paths": path_reports, "selections": selections,
    }


def paired_summary(rows: list[dict], bootstrap_seed: int, replicates: int) -> dict:
    changes = []
    counts: Counter[str] = Counter()
    by_tail: dict[float, Counter[str]] = {}
    for row in rows:
        for selection in row["selections"]:
            multiplier = selection["tail_weight_multiplier"]
            tail_counts = by_tail.setdefault(multiplier, Counter())
            choices = selection["selected"]
            b2_id = choices["B2"]["path"]
            b2 = row["paths"][b2_id]
            for name, choice in choices.items():
                if name == "B2":
                    continue
                b1 = row["paths"][choice["path"]]
                delta = np.asarray(b2["realized_exposure_by_block"]) - b1["realized_exposure_by_block"]
                changes.append(delta)
                key = "lower" if delta.mean() < -NUMERICAL_TOLERANCE else (
                    "higher" if delta.mean() > NUMERICAL_TOLERANCE else "tied"
                )
                for tally in (counts, tail_counts):
                    tally[key] += 1
                    tally["comparisons"] += 1
                    tally["different_timed_path"] += b2_id != choice["path"]
                    tally["different_native_timed_path"] += (
                        choices["B2"]["native_candidate_path"] != choice["native_candidate_path"]
                    )
                selection.setdefault("B2_minus_B1", {})[name] = {
                    "same_timed_path": b2_id == choice["path"],
                    "mean_realized_exposure": float(delta.mean()),
                    "realized_cvar": b2["realized_cvar"] - b1["realized_cvar"],
                    "realized_constraint_violation_count": (
                        b2["realized_constraint_violation_count"] - b1["realized_constraint_violation_count"]
                    ),
                }
    result: dict = {"counts": dict(counts), "by_tail_weight_multiplier": by_tail}
    if changes:
        by_block = np.mean(changes, axis=0)
        rng = np.random.default_rng(bootstrap_seed)
        resampled = rng.choice(by_block, size=(replicates, len(by_block)), replace=True).mean(axis=1)
        result.update(mean_paired_realized_exposure_delta=float(by_block.mean()),
                      conditional_block_bootstrap_95_interval=np.quantile(resampled, [.025, .975]).tolist())
    return result


def coupling_report(settings: dict) -> dict:
    seed, members = settings["forecast_seed"], settings["member_count"]
    first, last = settings["holdout_blocks"]
    if not FIT_BLOCK_SPAN[1] <= first < last <= len(fixture()["issue_day"]):
        raise ValueError("C1 evaluation needs a nonempty truth partition after the fitting blocks.")
    offsets = fixture()["issue_day"]
    if 24 * (offsets[first] - offsets[FIT_BLOCK_SPAN[1] - 1]) <= LEADS[-1]:
        raise ValueError("C1 fitting and evaluation windows would overlap.")

    @lru_cache
    def worlds(case: Case, vessel_id: str):
        ensemble = pairings(case, seed, members, settings["additional_independent_seeds"])
        arrays, truths = synthetic_truths(ensemble["B2"], VESSELS[vessel_id], (first, last))
        return ensemble, arrays, truths

    cases = {}
    rows = []
    for design in settings["designs"]:
        for vessel_id in settings["vessels"]:
            ensemble, arrays, truths = worlds(design["case"], vessel_id)
            if design["case"] not in cases:
                truth_features = feature_pairs(*arrays[:2])
                cases[design["case"]] = {
                    "held_out": dependence_diagnostics(*arrays),
                    "pairings": {
                        key: {
                            "scenario_id": scenario.id,
                            "matched_marginals": matched_marginals(ensemble["B2"], scenario),
                            "dependence": dependence_diagnostics(scenario.sic, scenario.iceberg_m,
                                                                 scenario.wind_m_s, scenario.current_m_s),
                            "legacy_feature_scores": ensemble_metrics(
                                feature_pairs(scenario.sic, scenario.iceberg_m), truth_features
                            ),
                        }
                        for key, scenario in ensemble.items()
                    },
                }
            rows.append(comparison(design, vessel_id, ensemble, truths, settings["tail_weight_multipliers"]))
    config_files = ("coupling_ablation", "evaluation", "region", "vessels", "objectives", "evidence")
    return {
        "mode": "synthetic-fixture",
        "settings": settings,
        "fit_blocks_inclusive": [FIT_BLOCK_SPAN[0], FIT_BLOCK_SPAN[1] - 1],
        "truth_block_ids_in_order": list(range(first, last)),
        "cvar_level": Q,
        "candidate_protocol": "Native candidate generation followed by common-union reranking and native checks.",
        "paired_summary": paired_summary(rows, settings["bootstrap_seed"], settings["bootstrap_replicates"]),
        "dependence_by_case": cases,
        "route_experiments": rows,
        "input_digests": {
            "demo_validation_blocks.npz": sha256(ROOT / "data/demo_validation_blocks.npz"),
            **{f"{name}.json": sha256(ROOT / "configs" / f"{name}.json") for name in config_files},
        },
        "limitations": [
            "Shared-forcing synthetic fixture; no real incident calibration or matched issue-time iceberg targets.",
            "The approximate candidate union, single regional grid and prescribed synthetic events condition results.",
            "The paired bootstrap resamples shared truth blocks across all comparisons; it is conditional on this "
            "design and cannot establish operational benefit.",
        ],
    }
