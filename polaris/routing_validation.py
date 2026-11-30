"""Bounded exact routing references and independently computed numerical checks."""

from dataclasses import replace
from datetime import timedelta

import numpy as np

from polaris.data import Mode
from polaris.decision import Policy, cells, evaluate
from polaris.hazard import VESSELS, HazardField, field
from polaris.routing import (
    MODES,
    NEIGHBORS,
    SCALES,
    Q,
    Route,
    RouteGraph,
    RouteMode,
    cvar,
    objective_weights,
    optimize,
    route_candidates,
)
from polaris.scenarios import ISSUE, LEADS, ScenarioSet, build


def reference_cvar(losses: np.ndarray, level: float) -> float:
    """Minimize the empirical threshold-plus-excess representation over attained losses."""
    return min(float(z + np.maximum(losses - z, 0).mean() / (1 - level)) for z in losses)


def reference_score(route: Route, mode: RouteMode, preference: float) -> float:
    metrics = (route.distance, route.eta, route.fuel, float(route.loss.mean()), reference_cvar(route.loss, Q))
    return float(sum(weight * value / scale for weight, value, scale in zip(
        objective_weights(mode, preference), metrics, SCALES, strict=True
    )))


def sic_fixture(sic: np.ndarray, step_km: int, label: str) -> ScenarioSet:
    initial = build(members=sic.shape[0])
    rows, columns = sic.shape[2:]
    empty = np.zeros((rows, columns), dtype=bool)
    return replace(
        initial, id=label, sic=sic,
        x_m=np.arange(columns, dtype=float) * step_km * 1_000,
        y_m=np.arange(rows, dtype=float) * step_km * 1_000,
        observed_sic=sic[:, 0].mean(axis=0), land=empty, restricted=empty, missing=empty,
        sic_age_h=np.zeros((rows, columns)), assess_icebergs=False, assess_wind=False, assess_current=False,
    )


def exact_fixture(spec: dict) -> HazardField:
    """Construct the finite-horizon synthetic field used by both search methods."""
    rows, columns = spec["shape"]
    last_bin = spec["last_bin"]
    if not (2 <= rows <= 4 and 2 <= columns <= 5 and 1 <= last_bin <= 7):
        raise ValueError("Reference fixtures must fit in 4 by 5 cells and 7 travel bins.")
    rng = np.random.default_rng(spec["seed"])
    kind = spec["design"]
    members = spec.get("members", 8)
    sic = rng.uniform(.02, .62, size=(members, len(LEADS), rows, columns))
    if kind == "front":
        sic *= .45
        for t in range(1, last_bin + 1):
            sic[:, t, 1, (t + 1) % columns] = .79
    if kind == "persistent":
        # Member-pattern anomalies repeat in space and time, with differing row loadings.
        levels = np.roll(np.eye(members)[:rows], 1, axis=1).T[:, None, :, None]
        sic = np.clip(sic * .53 + .47 * levels, 0, .72)
    if kind == "gaps":
        sic[:, 1:, 0, columns // 2] = np.nan
    if kind == "barrier":
        sic[:, 1:, :, columns // 2] = np.nan
    sic[:, last_bin + 1:] = np.nan
    scenario = sic_fixture(sic, spec["step_km"], spec["id"])
    if kind == "gaps":
        land = scenario.land.copy()
        land[-1, columns // 2] = True
        scenario = replace(scenario, land=land)
    return field(scenario, VESSELS[spec["vessel"]])


def exact_case(spec: dict, *, strict: bool = True, evidence_gap: bool = False,
               start_cell: tuple[int, int] = (1, 0)) -> dict:
    """Exhaust all first-arrival walks under the production discrete edge model."""
    grid = exact_fixture(spec)
    if evidence_gap:
        missing = grid.scenario.missing.copy()
        missing[1, missing.shape[1] // 2] = True
        grid = field(replace(grid.scenario, missing=missing), grid.vessel)
    vessel, scenario = grid.vessel, grid.scenario
    last_bin = spec["last_bin"]
    graph = RouteGraph(grid, strict=strict)
    start, goal = start_cell, (1, graph.columns - 1)
    best: dict[RouteMode, tuple[float, Route]] = {}
    count = 0

    def walk(route: Route) -> None:
        nonlocal count
        y, x, t = route.path[-1]
        if (y, x) == goal:
            count += 1
            for mode in MODES:
                score = reference_score(route, mode, vessel.risk_preference)
                if mode not in best or score < best[mode][0]:
                    best[mode] = (score, route)
            return
        if t == last_bin:
            return
        for dy, dx in NEIGHBORS:
            edge = graph.edge(route.path[-1], (y + dy, x + dx))
            if edge is not None:
                walk(Route(
                    (*route.path, edge.arrival), ISSUE, route.distance + edge.km, route.eta + edge.hours,
                    route.fuel + edge.fuel, route.loss + edge.loss, (),
                ))

    if graph.valid(start, 0):
        walk(Route(((*start, 0),), ISSUE, 0., 0., 0., np.zeros(len(scenario.member_ids)), ()))
    candidate_paths = {route.path for route in route_candidates(graph, start, goal, ISSUE)}
    approximate = optimize(grid, start, goal, ISSUE, strict=strict)
    results: dict[RouteMode, dict] = {}
    for mode in MODES:
        if mode not in best or mode not in approximate:
            results[mode] = {"exact_found": mode in best, "approximate_found": mode in approximate}
            continue
        optimal, exact = best[mode]
        chosen = approximate[mode]
        found = chosen.score(mode, vessel.risk_preference)
        gap = found - optimal
        results[mode] = {
            "exact_found": True, "approximate_found": True,
            "exact_score": optimal, "approximate_score": found,
            "absolute_gap": max(0., gap) if gap >= -1e-12 else gap,
            "relative_gap": max(0., gap) / optimal if optimal > 0 and gap >= -1e-12 else None,
            "exact_path": exact.path, "approximate_path": chosen.path,
            "exact_path_in_candidate_set": exact.path in candidate_paths,
            "exact_cvar_90": reference_cvar(exact.loss, Q), "approximate_cvar_90": cvar(chosen.loss, Q),
            "independent_score_error": abs(found - reference_score(chosen, mode, vessel.risk_preference)),
        }
    return {"fixture": spec, "start": start, "goal": goal, "feasible_terminal_paths": count,
            "candidate_schedules": len(candidate_paths), "objectives": results}


def timed_loss_check() -> dict:
    """Analytic two-edge fixture with disjoint upper-tail members on the two legs."""
    vessel = VESSELS["research"]
    sic = np.zeros((8, len(LEADS), 1, 3))
    # Leg durations are four hours each. Each midpoint carries two hours of
    # weight, and the final arrival carries one. Start-time destination SIC
    # is different from its arrival state and should never affect the loss.
    sic[:2, 1, 0, :2] = [.6, .6]
    sic[2:4, 3, 0, 1:] = [.5, .5]
    sic[4, 4, 0, 2] = .3
    sic[5, 0, 0, 2] = .45
    scenario = sic_fixture(sic, 50, "timed-member-loss")
    graph = RouteGraph(field(scenario, vessel))
    route = graph.replay(((0, 0), (0, 1), (0, 2)), ISSUE)
    if route is None:
        raise RuntimeError("The analytic timed-loss route should be feasible.")
    expected = np.array([2 * (.6 / vessel.ice_limit)**2] * 2
                        + [2 * (.5 / vessel.ice_limit)**2] * 2
                        + [(.3 / vessel.ice_limit)**2, 0., 0., 0.])
    edge_cvars = [cvar(graph.edge_loss(a, b), Q) for a, b in zip(route.path, route.path[1:])]
    return {
        "path": route.path, "member_ids": scenario.member_ids, "expected_member_losses": expected.tolist(),
        "computed_member_losses": route.loss.tolist(), "max_member_error": float(np.max(abs(route.loss - expected))),
        "expected_cvar_90": reference_cvar(expected, Q), "computed_cvar_90": cvar(route.loss, Q),
        "sum_of_edge_cvar_90": sum(edge_cvars), "computed_cvar_70": cvar(route.loss, .70),
        "expected_cvar_70": reference_cvar(expected, .70),
    }


def replan_checks() -> dict:
    """Use a small real graph with a below-margin improvement after an issue update."""
    vessel = VESSELS["research"]
    sic = np.full((8, len(LEADS), 3, 5), .05)
    historical = sic.copy()
    historical[:, :, 1, 2] = .74
    baseline = field(sic_fixture(historical, 12, "temporary-ice-block"), vessel)
    found = optimize(baseline, (1, 0), (1, 4), ISSUE + timedelta(hours=4))["balanced"]
    updated = sic_fixture(sic, 12, "reopened-shortcut")
    updated = replace(updated, issue_time=ISSUE + timedelta(hours=2),
                      sic_age_h=np.full_like(updated.sic_age_h, 25.))
    latest = field(updated, vessel)
    revised = RouteGraph(latest).replay(cells(found), found.depart)
    if revised is None:
        raise RuntimeError("The previously selected detour should remain feasible.")
    alternative = optimize(latest, (1, 0), (1, 4), found.depart)["balanced"]
    results = {}
    policies: tuple[Policy, ...] = ("hysteresis", "threshold-only")
    for policy in policies:
        trace, selected = evaluate(found, baseline, latest, "balanced", policy, explain=False)
        results[policy] = {
            "decision": trace["decision"], "triggers": trace["trigger_conditions"],
            "departure_time": selected.depart.isoformat() if selected else None,
            "path": selected.path if selected else None, "switch_margin": trace["switch_margin"],
        }
    return {
        "original_path": found.path, "replayed_path": revised.path,
        "depart_at": found.depart.isoformat(), "previous_issue_time": baseline.scenario.issue_time.isoformat(),
        "new_issue_time": latest.scenario.issue_time.isoformat(),
        "objective_gain": revised.score("balanced", vessel.risk_preference)
        - alternative.score("balanced", vessel.risk_preference), "policies": results,
    }


def routing_report(settings: list[dict]) -> dict:
    cases = [exact_case(spec) for spec in settings]
    results = [value for case in cases for value in case["objectives"].values()]
    compared = [value for value in results if value["exact_found"] and value["approximate_found"]]
    return {
        "mode": Mode.SYNTHETIC.value, "forecast_issue_time": ISSUE.isoformat(),
        "scope": "Exact over shared discrete feasible edges, including cycles before first arrival. "
                 "No waiting edges or continuous-course optimality claim.",
        "exact_cases": cases,
        "summary": {
            "comparisons": len(compared),
            "positive_gaps": sum(result["absolute_gap"] > 1e-12 for result in compared),
            "max_absolute_gap": max((result["absolute_gap"] for result in compared), default=None),
            "max_relative_gap": max((result["relative_gap"] for result in compared), default=None),
            "max_independent_score_error": max((result["independent_score_error"] for result in compared), default=None),
            "feasibility_disagreements": sum(result["exact_found"] != result["approximate_found"] for result in results),
        },
        "timed_member_loss_check": timed_loss_check(), "replanning_check": replan_checks(),
    }
