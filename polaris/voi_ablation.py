"""Synthetic navigation VOI diagnostics and held-out route decision controls."""

from dataclasses import replace
from datetime import timedelta
from time import perf_counter_ns

import numpy as np

from polaris.data import Mode
from polaris.evaluate import realize, synthetic_truths
from polaris.hazard import VESSELS, field
from polaris.routing import Route, RouteGraph, optimize, route_candidates
from polaris.routing_validation import sic_fixture
from polaris.scenarios import FIT_BLOCK_SPAN, LEADS, REGION, build
from polaris.voi import CANDIDATES, ObservationTrial, candidate_measurement, evaluate_policies, samples

SENSOR_CELLS = {"north-sic": (1, 3), "south-sic": (3, 3), "off-route-sic": (0, 3)}
ROUTE_CELLS = {
    "north": ((2, 0), *((1, col) for col in range(1, 6)), (2, 6)),
    "south": ((2, 0), *((3, col) for col in range(1, 6)), (2, 6)),
}


def choices_report(routes: list[Route], labels: list[str], forecast: np.ndarray, realized: np.ndarray,
                   violations: np.ndarray, trials: dict[str, ObservationTrial], seed: int
                   ) -> tuple[dict, dict]:
    report, runtime = evaluate_policies(forecast, realized, trials, seed)
    oracle = realized.min(axis=0)
    feasible_oracle = np.min(np.where(violations, np.inf, realized), axis=0)
    eligible_episodes = np.isfinite(feasible_oracle)
    for metrics in report["policies"].values():
        idx = metrics.pop("episode_actions")
        metrics["selected_action_counts"] = dict(zip(
            labels, np.bincount(idx, minlength=len(labels)).tolist(), strict=True,
        ))
        selected_violations = violations[idx, np.arange(realized.shape[1])]
        metrics["selected_realized_violations"] = int(selected_violations.sum())
    return {
        **report,
        "held_out_episodes": realized.shape[1],
        "oracle_counts": np.bincount(realized.argmin(axis=0), minlength=len(routes)).tolist(),
        "episodes_with_any_feasible_route": int(eligible_episodes.sum()),
        "episodes_where_feasibility_changes_oracle_loss": int(
            np.count_nonzero(eligible_episodes & (feasible_oracle > oracle + 1e-12))
        ),
        "actions": [
            {"id": name, "path": route.path, "distance_km": route.distance, "eta_hours": route.eta,
             "forecast_mean_exposure": float(losses.mean()), "held_out_mean_exposure": float(actual.mean()),
             "held_out_oracle_gap_range": (float((actual - oracle).min()), float((actual - oracle).max())),
             "held_out_constraint_violations": int(infeasible.sum())}
            for route, name, losses, actual, infeasible in zip(routes, labels, forecast, realized, violations,
                                                              strict=True)
        ],
    }, runtime


def audit_corridor(settings: dict) -> tuple[dict, dict]:
    span = tuple(settings["test_block_span"])
    if tuple(settings["fit_block_span"]) != FIT_BLOCK_SPAN or not FIT_BLOCK_SPAN[1] <= span[0] < span[1] <= 96:
        raise ValueError("The corridor audit requires disjoint archived fit and test spans.")
    start_time = perf_counter_ns()
    vessel = VESSELS["research"]
    scenario = build(seed=settings["scenario_seed"], members=settings["members"])
    grid = field(scenario, vessel)
    lead = settings["departure_lead_hours"]
    depart = scenario.issue_time + timedelta(hours=lead)
    endpoints = (tuple(REGION["start"]), tuple(REGION["goal"]), depart)
    truth_arrays, truths = synthetic_truths(scenario, vessel, span)
    trials = {}
    catalog: dict[str, dict] = {}
    for candidate in CANDIDATES:
        available = candidate_measurement(candidate, scenario, lead)
        if available is None:
            catalog[candidate.id] = {"feasible": False}
            continue
        forecast, feasible = available
        catalog[candidate.id] = {"lead_hours": candidate.lead_hours, "feasible": feasible,
                                 "forecast_sd_native_units": float(forecast.std())}
        if feasible:
            trials[candidate.id] = ObservationTrial(
                forecast, samples(candidate, truth_arrays[0], truth_arrays[1]), candidate.acquisition_cost,
                30_000 if candidate.row is None else .10,
            )
    setup_ms = (perf_counter_ns() - start_time) / 1e6
    policies, runtime = {}, {}
    for label in ("archived_objective_winners", "full_generated_candidates"):
        start_time = perf_counter_ns()
        if label == "archived_objective_winners":
            routes = list({route.path: route for route in optimize(grid, *endpoints).values()}.values())
        else:
            routes = list(route_candidates(RouteGraph(grid), *endpoints))
        forecast_loss = np.stack([route.loss for route in routes])
        results = [[realize(route, truth) for truth in truths] for route in routes]
        realized = np.array([[item[0] for item in row] for row in results])
        violations = np.array([[item[1] for item in row] for row in results])
        route_and_loss_ms = (perf_counter_ns() - start_time) / 1e6
        policies[label], times = choices_report(
            routes, [f"route-{i}" for i in range(len(routes))], forecast_loss, realized, violations, trials,
            settings["resampling_seed"],
        )
        runtime[label] = {"prepare_routes_and_losses_ms": route_and_loss_ms, **times}
    return {
        "dataset_id": scenario.dataset_id, "model_version": scenario.model_version,
        "scenario_set_id": scenario.id, "issue_time": scenario.issue_time.isoformat(),
        "depart_at": depart.isoformat(), "fit_block_span": FIT_BLOCK_SPAN, "test_block_span": span,
        "candidate_signals": catalog, "candidate_sets": policies,
    }, {"setup_ms": setup_ms, **runtime}


def simulate_sic(design: dict, settings: dict, size: int, rng: np.random.Generator
                 ) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Generate bounded ice bands plus an independent varying off-route patch."""
    regime = rng.choice([-1., 1.], size=size)
    local_noise = rng.normal(0, .012, size=(size, 2))
    common_noise = rng.normal(0, .022, size=size)
    transition = np.interp(LEADS, [0, settings["observation_lead_hours"], settings["transition_end_hour"]],
                           [0., design["early_sic_anomaly"], design["late_sic_anomaly"]])
    sic = np.full((size, len(LEADS), 5, 7), .16)
    active = LEADS > 0
    for side, row in enumerate((1, 3)):
        sign = 1 if side == 0 else -1
        track = (.34 + sign * design["north_mean_offset"] + sign * regime[:, None] * transition
                 + (common_noise + local_noise[:, side])[:, None] * active)
        sic[:, :, row, 1:6] = np.clip(track[:, :, None], .03, .67)
    patch = rng.uniform(-.25, .25, size=size)
    sic[:, :, 0, 3] = .34 + patch[:, None] * active
    t = int(np.flatnonzero(LEADS == settings["observation_lead_hours"])[0])
    signals = {
        key: np.clip(sic[:, t, row, col] + rng.normal(0, settings["measurement_sd_sic"], size), 0, 1)
        for key, (row, col) in SENSOR_CELLS.items()
    }
    return sic, signals


def route_control(design: dict, settings: dict) -> tuple[dict, dict]:
    start_time = perf_counter_ns()
    fit_seed, test_seed = np.random.SeedSequence(settings["seed"]).spawn(2)
    fit_sic, fit_signals = simulate_sic(design, settings, settings["fit_episodes"], np.random.default_rng(fit_seed))
    held_sic, held_signals = simulate_sic(design, settings, settings["test_episodes"], np.random.default_rng(test_seed))
    scaffold = sic_fixture(fit_sic[:8], settings["step_km"], f"voi-{design['id']}")
    restricted = scaffold.restricted.copy()
    restricted[2, 2:5] = True
    vessel = VESSELS["research"]
    depart = scaffold.issue_time + timedelta(hours=settings["departure_lead_hours"])
    if settings["observation_lead_hours"] > settings["departure_lead_hours"]:
        raise ValueError("Controlled observations must arrive before or at departure.")

    def graph(sic: np.ndarray, label: str) -> RouteGraph:
        scenario = replace(scaffold, sic=sic, restricted=restricted,
                           member_ids=tuple(f"{label}:{i}" for i in range(len(sic))))
        # A per-member ceiling makes the held-out joint graph equivalent to each individual
        # member for the SIC capability check. Other environmental components are disabled.
        if not (np.isfinite(sic).all() and np.max(sic) < vessel.ice_limit):
            raise ValueError("The controlled corridors must stay within the vessel SIC limit in every episode.")
        return RouteGraph(field(scenario, vessel))

    fit, held = graph(fit_sic, "fit"), graph(held_sic, "test")
    routes = []
    for cells in ROUTE_CELLS.values():
        route = fit.replay(cells, depart)
        if route is None:
            raise ValueError("A prespecified controlled route is infeasible in the forecast.")
        routes.append(route)
    forecast = np.stack([route.loss for route in routes])
    realized = []
    for route in routes:
        edges = list(zip(route.path, route.path[1:]))
        if not all(held.timed_edge_is_feasible(a, b) for a, b in edges):
            raise ValueError("A prespecified schedule is infeasible in the control realizations.")
        realized.append(np.sum([held.edge_loss(a, b) for a, b in edges], axis=0))
    realized_loss = np.stack(realized)
    setup_ms = (perf_counter_ns() - start_time) / 1e6
    results, runtime = {}, {}
    for multiplier in settings["cost_multipliers"]:
        trials = {
            key: ObservationTrial(signal, held_signals[key], settings["candidate_costs"][key] * multiplier, .10)
            for key, signal in fit_signals.items()
        }
        identifier = str(multiplier)
        results[identifier], runtime[identifier] = choices_report(
            routes, list(ROUTE_CELLS), forecast, realized_loss, np.zeros_like(realized_loss, dtype=bool),
            trials, settings["random_policy_seed"],
        )
    return {"design": design, "cost_sweep": results}, {"prepare_routes_and_losses_ms": setup_ms, "sweep": runtime}


def voi_report(settings: dict, archived: dict) -> tuple[dict, dict]:
    original, original_times = audit_corridor(archived)
    controls, control_times = {}, {}
    design_settings = settings["synthetic_route_control"]
    for design in design_settings["designs"]:
        controls[design["id"]], control_times[design["id"]] = route_control(design, design_settings)
    return {
        "mode": Mode.SYNTHETIC.value, "contribution": "C3-exploratory",
        "configuration": settings, "corridor_audit": original, "route_controls": controls,
        "sensor_cells": SENSOR_CELLS,
        "scope": "One hypothetical pre-departure reading, fixed timed candidates, expected severity-hours.",
    }, {"corridor_audit": original_times, "route_controls": control_times}
