"""Route update triggers, hysteresis and structured counterfactual outcomes."""

from typing import Literal

from polaris.hazard import HazardField, field
from polaris.routing import OBJECTIVES, Q, Route, RouteGraph, RouteMode, cvar, optimize
from polaris.scenarios import counterfactual

Policy = Literal["hysteresis", "threshold-only", "always"]


def summarize(route: Route | None) -> dict | None:
    if route is None:
        return None
    return {"expected_exposure": float(route.loss.mean()), "tail_exposure": cvar(route.loss, Q),
            "eta_hours": route.eta, "warnings": list(route.warnings)}


def cells(route: Route) -> tuple[tuple[int, int], ...]:
    return tuple((y, x) for y, x, _ in route.path)


def evaluate(old: Route, previous: HazardField, updated: HazardField, mode: RouteMode,
             policy: Policy = "hysteresis", explain: bool = True) -> tuple[dict, Route | None]:
    # This prototype reevaluates a planned route before vessel departure.
    path = cells(old)
    revised = RouteGraph(updated).replay(path, old.depart)
    thresholds = OBJECTIVES["triggers"]
    expected_delta = float(revised.loss.mean() - old.loss.mean()) if revised else None
    tail_delta = cvar(revised.loss, Q) - cvar(old.loss, Q) if revised else None
    previous_spread = cvar(old.loss, Q) - float(old.loss.mean())
    spread_delta = tail_delta - expected_delta if tail_delta is not None and expected_delta is not None else None
    reasons = []
    if revised is None:
        reasons.append("CORRIDOR_INFEASIBLE_OR_UNSUPPORTED")
    if expected_delta is not None and expected_delta > thresholds["expected_delta"]:
        reasons.append("EXPECTED_EXPOSURE_INCREASED")
    if tail_delta is not None and tail_delta > thresholds["tail_delta"]:
        reasons.append("TAIL_EXPOSURE_INCREASED")
    if spread_delta is not None and spread_delta > thresholds["tail_delta"]:
        reasons.append("UNCERTAINTY_EXPANDED")
    if revised and set(revised.warnings) - set(old.warnings):
        reasons.append("EVIDENCE_DETERIORATED")
    if policy == "always":
        reasons.append("SCHEDULED_REEVALUATION")
    selected = revised
    alternative = None
    preference = updated.vessel.risk_preference
    margin = thresholds["switch_margin"] if policy == "hysteresis" else 0.
    if reasons:
        choices = optimize(updated, path[0], path[-1], old.depart)
        alternative = choices.get(mode)
        if alternative and (revised is None or revised.score(mode, preference) -
                            alternative.score(mode, preference) > margin):
            selected = alternative
    switched = bool(selected and cells(selected) != path)
    attribution = []
    if explain and switched:
        for component in ("iceberg", "sea_ice", "evidence"):
            held = field(counterfactual(updated.scenario, previous.scenario, component), updated.vessel)
            held_trace, held_route = evaluate(old, previous, held, mode, policy, explain=False)
            attribution.append({
                "held_component": component, "would_switch": held_trace["switched"],
                "same_selected_geometry": held_route is not None and selected is not None and
                cells(held_route) == cells(selected),
                "triggers": held_trace["trigger_conditions"],
            })
    trace = {
        "previous_scenario_set": previous.scenario.id, "new_scenario_set": updated.scenario.id,
        "previous_issue_time": previous.scenario.issue_time.isoformat(),
        "new_issue_time": updated.scenario.issue_time.isoformat(),
        "scenario_event": updated.scenario.event,
        "triggered": bool(reasons), "trigger_conditions": reasons, "switched": switched,
        "decision": "switch" if switched else "retain" if selected else "abstain",
        "reason": ("A feasible alternative cleared the switching threshold." if switched else
                   "No feasible corridor under the updated conditions." if selected is None else
                   "The existing route stayed feasible and no alternative cleared the switching threshold."
                   if reasons else "The update stayed below the re-evaluation thresholds."),
        "before": summarize(old), "existing_under_update": summarize(revised), "after": summarize(selected),
        "candidate_under_update": summarize(alternative),
        "expected_delta": expected_delta, "tail_delta": tail_delta, "spread_delta": spread_delta,
        "previous_tail_spread": previous_spread,
        "switch_margin": margin, "counterfactuals": attribution, "policy": policy,
        "provenance": "synthetic-fixture",
    }
    return trace, selected
