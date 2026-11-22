"""Controlled dependence, evidence and exact-optimization benchmarks."""

from dataclasses import replace
from datetime import timedelta

import numpy as np

from polaris.data import Mode
from polaris.evaluate import feature_pairs, realize, synthetic_truths
from polaris.hazard import VESSELS, HazardField, field
from polaris.quality import EXCLUDED_EVIDENCE_REASONS, FRESHNESS
from polaris.routing import (
    MODES,
    NEIGHBORS,
    Cell,
    Q,
    Route,
    RouteGraph,
    cvar,
    optimize,
    route_candidates,
)
from polaris.scenarios import ISSUE, LEADS, REGION, build


def realized_summary(route: Route, truths: list[HazardField]) -> dict:
    exposure, violations = zip(*(realize(route, truth) for truth in truths), strict=True)
    return {"mean_exposure": float(np.mean(exposure)), "tail_exposure": cvar(np.asarray(exposure), Q),
            "constraint_violation_rate": float(np.mean(violations))}


def dependence_case(settings: dict, truths: list[HazardField]) -> dict:
    vessel = VESSELS["research"]
    start, goal = tuple(REGION["start"]), tuple(REGION["goal"])
    depart = ISSUE + timedelta(hours=settings["departure_lead_hours"])
    independent = build("initial", "independent", seed=settings["seed"], members=settings["members"])
    coupled = build("initial", "coupled", seed=settings["seed"], members=settings["members"])
    grids = {s.method: field(s, vessel) for s in (independent, coupled)}
    selected = {}
    evaluations = {}
    for method, grid in grids.items():
        choices = route_candidates(RouteGraph(grid, strict=False), start, goal, depart)
        ranked = sorted(choices, key=lambda candidate: candidate.score("balanced", vessel.risk_preference))
        route = ranked[0] if ranked else None
        selected[method] = route
        features = feature_pairs(grid.scenario.sic, grid.scenario.iceberg_m)
        evaluations[method] = {
            "scenario_set_id": grid.scenario.id,
            "sic_iceberg_northing_correlation_72h": float(np.corrcoef(features.T)[0, 1]),
            "distinct_candidate_paths": len(choices),
            "balanced_runner_up_objective_gap": (
                ranked[1].score("balanced", vessel.risk_preference) - ranked[0].score("balanced", vessel.risk_preference)
            ) if len(ranked) > 1 else None,
            "balanced": {
                "realized": realized_summary(route, truths),
                "forecast_mean_exposure": float(route.loss.mean()),
                "forecast_tail_exposure": cvar(route.loss, Q),
            } if route else None,
        }
    a, b = selected["independent"], selected["coupled"]
    paired = None
    if a is not None and b is not None:
        # Test what pairing changes while holding the independent route geometry fixed.
        held = RouteGraph(grids["coupled"], strict=False).replay(tuple((y, x) for y, x, _ in a.path), depart)
        paired = {
            "same_selected_schedule": a.path == b.path,
            "same_selected_geometry": tuple((y, x) for y, x, _ in a.path) == tuple((y, x) for y, x, _ in b.path),
            "B2_minus_B1_mean_realized_exposure": float(np.mean(
                [realize(b, truth)[0] - realize(a, truth)[0] for truth in truths]
            )),
            "coupling_tail_delta_on_B1_path": cvar(held.loss, Q) - cvar(a.loss, Q) if held else None,
        }
    return {**settings, "departure_time": depart.isoformat(), "methods": evaluations, "paired": paired}


def quality_cases(settings: dict, truths: list[HazardField]) -> dict:
    vessel = VESSELS["research"]
    scenario_args = {"seed": settings["scenario_seed"], "members": settings["members"]}
    initial, withheld = build(**scenario_args), build("withheld", **scenario_args)
    grid_gap = replace(initial, id=f"{initial.id}-sic-gap",
                       sic=np.where(withheld.missing[None, None], np.nan, initial.sic))
    scenarios = {
        "fresh": (initial, settings["departure_lead_hours"]),
        "withheld_observations": (withheld, settings["departure_lead_hours"]),
        "numerical_sic_gap": (grid_gap, settings["departure_lead_hours"]),
        "moderately_stale_iceberg": (build("stale", **scenario_args), settings["departure_lead_hours"]),
        "severely_stale_iceberg": (
            replace(initial, id=f"{initial.id}-severe-age",
                    iceberg_age_h=FRESHNESS["iceberg"]["exclude_after_hours"] + 24),
            settings["departure_lead_hours"],
        ),
        "missing_iceberg_age": (replace(initial, id=f"{initial.id}-missing-age", iceberg_age_h=None),
                                settings["departure_lead_hours"]),
        "no_travel_horizon": (initial, int(LEADS[-1])),
    }
    start, goal = tuple(REGION["start"]), tuple(REGION["goal"])
    policies = {}
    for name, strict in (("hazard_only", False), ("evidence_aware", True)):
        runs = {}
        for case, (scenario, lead) in scenarios.items():
            depart = ISSUE + timedelta(hours=lead)
            chosen = optimize(field(scenario, vessel), start, goal, depart, strict=strict).get("balanced")
            unsupported = bool(chosen and EXCLUDED_EVIDENCE_REASONS.intersection(chosen.warnings))
            runs[case] = {
                "issued_at": scenario.issue_time.isoformat(), "scenario_set_id": scenario.id,
                "departure_time": depart.isoformat(), "abstained": chosen is None,
                "selected_unsupported_route": unsupported,
                "warnings": list(chosen.warnings) if chosen else [],
                "modeled_mean_exposure": float(chosen.loss.mean()) if chosen and not unsupported else None,
                "modeled_tail_exposure": cvar(chosen.loss, Q) if chosen and not unsupported else None,
                "realized_on_common_fixture": realized_summary(chosen, truths) if chosen else None,
            }
        policies[name] = {
            "runs": runs, "scenario_count": len(runs),
            "abstention_rate": sum(bool(r["abstained"]) for r in runs.values()) / len(runs),
            "false_reassurance_rate": sum(bool(r["selected_unsupported_route"]) for r in runs.values()) / len(runs),
        }
    return {
        "policy_comparison": policies,
        "false_reassurance_definition": "Fraction of specified stress cases in which a policy selects an "
                                       "evidence-ineligible route. This measures unsupported recommendations.",
    }


def exact_routing(settings: dict) -> dict:
    """Enumerate every feasible timed path, including cycles, in a bounded forecast horizon."""
    rows, columns = 3, 5
    last_bin = settings["last_arrival_bin"]
    if not 4 <= last_bin <= 6:
        raise ValueError("The reference search is bounded to four through six arrival bins.")
    initial = build(members=8)
    vessel = VESSELS["research"]
    rng = np.random.default_rng(settings["seed"])
    sic = rng.uniform(.02, .62, size=(len(initial.member_ids), len(LEADS), rows, columns))
    sic[:, last_bin + 1:] = np.nan
    empty = np.zeros((rows, columns), dtype=bool)
    scenario = replace(initial, sic=sic, x_m=np.arange(columns) * 10_000., y_m=np.arange(rows) * 10_000.,
                       observed_sic=sic[:, 0].mean(axis=0), land=empty, restricted=empty, missing=empty,
                       sic_age_h=np.zeros_like(empty, dtype=float), assess_icebergs=False,
                       assess_wind=False, assess_current=False)
    grid = field(scenario, vessel)
    graph = RouteGraph(grid)
    start: Cell = (1, 0)
    goal: Cell = (1, 4)

    def paths(route: Route):
        y, x, _ = route.path[-1]
        if (y, x) == goal:
            yield route
            return
        for dy, dx in NEIGHBORS:
            edge = graph.edge(route.path[-1], (y + dy, x + dx))
            if edge is not None:
                yield from paths(Route(
                    (*route.path, edge.arrival), ISSUE, route.distance + edge.km,
                    route.eta + edge.hours, route.fuel + edge.fuel, route.loss + edge.loss, (),
                ))

    origin = Route(((*start, 0),), ISSUE, 0., 0., 0., np.zeros(len(initial.member_ids)), ())
    feasible = list(paths(origin))
    approximations = optimize(grid, start, goal, ISSUE)
    results = {}
    for mode in MODES:
        exact = min(feasible, key=lambda route: route.score(mode, vessel.risk_preference))
        approx = approximations[mode]
        optimal = exact.score(mode, vessel.risk_preference)
        found = approx.score(mode, vessel.risk_preference)
        results[mode] = {"exact_score": optimal, "approximate_score": found,
                         "absolute_gap": found - optimal, "relative_gap": (found - optimal) / optimal,
                         "exact_path": exact.path, "approximate_path": approx.path}
    return {
        "scope": "Tiny artificial discrete graph. The bound is exact for its shared edge model and horizon.",
        "shape": [rows, columns], "last_arrival_bin": last_bin, "feasible_terminal_paths": len(feasible),
        "objectives": results,
    }


def route_benchmarks(settings: dict) -> dict:
    spec = settings["synthetic"]
    initial = build(seed=spec["scenario_seed"], members=spec["members"])
    _, truths = synthetic_truths(initial, VESSELS["research"], tuple(spec["test_block_span"]))
    return {
        "mode": Mode.SYNTHETIC.value, "dataset_id": initial.dataset_id, "model_version": initial.model_version,
        "forecast_issue_time": ISSUE.isoformat(), "data_availability_cutoff": ISSUE.isoformat(),
        "coupling": [dependence_case(item, truths) for item in settings["coupling_sensitivity"]],
        "evidence": quality_cases(spec, truths), "exact_optimizer": exact_routing(settings["exact_routing"]),
        "limitations": [
            "Pairing tests preserve SIC and iceberg marginals. Independent pairing shuffles whole iceberg tracks.",
            "All paired routes are assessed on identical held-out simulated trajectories and SIC.",
            "The exact benchmark shares the prototype's discrete edge model and uses an artificial SIC field.",
        ],
    }
