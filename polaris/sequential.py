"""Waypoint navigation using issue-gated forecasts and separate verification."""

from dataclasses import dataclass
from datetime import timedelta
from math import ceil, hypot
from time import perf_counter

from polaris.decision import cells, summarize
from polaris.routing import OBJECTIVES, STEP_H, Cell, Q, Route, RouteGraph, cvar, route_candidates
from polaris.routing_validation import reference_cvar


@dataclass(frozen=True)
class Release:
    issued_hour: int
    available_hour: int
    graph: RouteGraph | None
    compute_hours: int = 0
    advisory: str | None = None


def latest(releases, hour):
    return max(
        (r for r in releases if r.issued_hour <= r.available_hour <= hour),
        key=lambda r: r.issued_hour,
        default=None,
    )


def triggers(active, previous, hour, periodic, policy):
    if active is None:
        return ["SUFFIX_UNAVAILABLE"]
    if policy == "R1":
        return ["PERIODIC"] if periodic else []
    if policy == "R0":
        return []
    limits = OBJECTIVES["triggers"]
    reasons = []
    if previous is not None:
        delta_mean = active.loss.mean() - previous.loss.mean()
        delta_tail = cvar(active.loss, Q) - cvar(previous.loss, Q)
        if delta_mean > limits["expected_delta"]:
            reasons.append("EXPECTED_EXPOSURE_INCREASED")
        if delta_tail > limits["tail_delta"]:
            reasons.append("TAIL_EXPOSURE_INCREASED")
        if delta_tail - delta_mean > limits["tail_delta"]:
            reasons.append("UNCERTAINTY_EXPANDED")
    if (
        policy in ("R3", "R4")
        and previous is not None
        and set(active.warnings) != set(previous.warnings)
    ):
        reasons.append("EVIDENCE_CHANGED")
    return reasons


def distance(graph, a, b):
    return hypot(graph.y_m[a[0]] - graph.y_m[b[0]], graph.x_m[a[1]] - graph.x_m[b[1]]) / 1000


def plan(graph, start, goal, depart, cache):
    tail = cache.get("tail_multiplier", 1.0)
    key = (graph, start, goal, depart, tail)
    if key not in cache:
        started = perf_counter()
        routes = route_candidates(graph, start, goal, depart)
        if "timing" in cache:
            cache["timing"].append(perf_counter() - started)
        for r in routes:
            if abs(cvar(r.loss, Q) - reference_cvar(r.loss, Q)) > 1e-10:
                raise ValueError("Independent route CVaR check failed")
        cache[key] = sorted(
            routes, key=lambda r: (r.score("balanced", graph.grid.vessel.risk_preference, tail_multiplier=tail), r.path)
        )
    return cache[key]


def choose(
    policy,
    route,
    graph,
    previous,
    position,
    goal,
    now,
    hour,
    last_review,
    last_switch,
    margin,
    cfg,
    cache,
    release,
    advisory_changed,
):
    active = graph.replay(route, now) if route else None
    baseline = previous.replay(route, now) if route and previous is not None else None
    reasons = triggers(active, baseline, hour, hour - last_review >= cfg["periodic_hours"], policy)
    if advisory_changed and policy in ("R3", "R4"):
        reasons.append("SOURCE_ADVISORY_CHANGED")
    if policy == "R0" or not reasons:
        return active, "continue_current_route" if active else "mandatory_safety_stop", [], reasons, None
    if release.compute_hours > cfg["max_compute_proxy_hours"]:
        return None, "replanning_timed_out", [], reasons, None
    try:
        candidates = plan(graph, position, goal, now, cache)
    except TimeoutError:
        return None, "replanning_timed_out", [], reasons, None
    if not candidates:
        return (
            active,
            "continue_current_route" if active else "no_feasible_alternative",
            [],
            reasons,
            None,
        )
    best = candidates[0]
    preference = graph.grid.vessel.risk_preference
    tail = cache.get("tail_multiplier", 1.0)
    gain = (active.score("balanced", preference, tail_multiplier=tail)
            - best.score("balanced", preference, tail_multiplier=tail)) if active else None
    barred = policy == "R4" and (
        hour - last_switch < cfg["cooldown_hours"] or (gain is not None and gain <= margin)
    )
    if active and (barred or gain is not None and gain <= 1e-12):
        return active, "continue_current_route", candidates, reasons, gain
    changed = route is not None and cells(best) != route
    return best, "replan_recommended" if changed else "route_accepted", candidates, reasons, gain


def operational_loss(trip, cfg, switch_cost):
    return (
        trip["exposure"]
        + trip["waiting_hours"] * cfg["wait_cost_per_hour"]
        + trip["switches"] * switch_cost
        + trip["violations"] * cfg["violation_cost"]
        + (
            0
            if trip["completed"]
            else cfg["incomplete_cost"] + cfg["remaining_cost_per_km"] * trip["remaining_km"]
        )
    )


def voyage(policy, releases, truth, cfg, margin, cache, *, observation=None, strict_periodic=False):
    start, goal = tuple(cfg["start"]), tuple(cfg["goal"])
    origin = truth.grid.scenario.issue_time
    position: Cell = start
    suffix = None
    initial_search_completed = False
    previous_release = None
    exposure = km = waiting = 0.0
    switches = violations = hour = reviews = 0
    last_switch = -cfg["cooldown_hours"]
    last_review = 0
    events = []
    while position != goal and hour < cfg["deadline_hours"]:
        now = origin + timedelta(hours=hour)
        release = latest(releases, hour)
        selected: Route | None = None
        candidates: list[Route] = []
        reasons: list[str] = []
        gain = None
        status = "forecast_unavailable"
        intervention = None
        strict = strict_periodic or policy in ("R3", "R4")
        if observation is not None and initial_search_completed:
            intervention = observation(release, position, goal, now, hour, suffix)
        if release is not None and release.graph is not None:
            physical = cache.setdefault(
                ("physical", release.graph), RouteGraph(release.graph.grid, strict=False)
            )
            graph = release.graph if strict else physical
            previous = (
                previous_release.graph if previous_release and previous_release is not release else None
            )
            if previous is not None and not strict:
                previous = cache.setdefault(
                    ("physical", previous), RouteGraph(previous.grid, strict=False)
                )
            if not initial_search_completed:
                try:
                    if release.compute_hours > cfg["max_compute_proxy_hours"]:
                        raise TimeoutError
                    first = plan(release.graph, position, goal, now, cache)
                except TimeoutError:
                    status = "replanning_timed_out"
                else:
                    initial_search_completed = True
                    if first:
                        selected, status = first[0], "route_accepted"
                        suffix = cells(selected)
                    else:
                        status = "no_feasible_alternative"
            elif intervention is None:
                selected, status, candidates, reasons, gain = choose(
                    policy,
                    suffix,
                    graph,
                    previous,
                    position,
                    goal,
                    now,
                    hour,
                    last_review,
                    last_switch,
                    margin,
                    cfg,
                    cache,
                    release,
                    previous_release is not None and previous_release.advisory != release.advisory,
                )
            if candidates or status == "replanning_timed_out" or (reasons and policy != "R0"):
                reviews += 1
                last_review = hour
            if selected is None and strict and suffix and physical.replay(suffix, now):
                if status != "replanning_timed_out":
                    status = "updated_evidence_required"
        if intervention is not None:
            status, updated_graph, selected = intervention
            if updated_graph is not None:
                graph = updated_graph
        active_path = suffix
        event = {
            "utc": now.isoformat(),
            "hour": hour,
            "position": position,
            "active": active_path,
            "remaining_km": distance(truth, position, goal),
            "vessel_top_speed_kmh": truth.grid.vessel.speed_kmh,
            "forecast_issue": release.issued_hour if release else None,
            "forecast_available": release.available_hour if release else None,
            "compute_proxy_hours": release.compute_hours if release else None,
            "source_advisory": release.advisory if release else None,
            "status": status,
            "triggers": reasons,
            "candidates": [cells(r) for r in candidates],
            "forecast_risk": summarize(selected),
            "predicted_score_gain": gain,
            **({"observation_intervention": intervention[0]} if intervention is not None else {}),
        }
        nxt = position
        end = hour + STEP_H
        loss = 0.0
        switched = False
        if selected:
            path = cells(selected)
            destination = path[1]
            planned = int(selected.path[1][2] - selected.path[0][2]) * STEP_H
            # Shared bridge sensor exposes only current-bin local conditions.
            local = truth.grid.mean_sic[hour // STEP_H, position[0], position[1]]
            speed = truth.grid.vessel.speed_kmh * (1 - 0.63 * local)
            motion = STEP_H * ceil(distance(truth, position, destination) / (speed * STEP_H))
            duration = max(planned, motion)
            origin_state, arrival = (
                (*position, hour // STEP_H),
                (*destination, (hour + duration) // STEP_H),
            )
            forecast_start = selected.path[0]
            forecast_end = (*destination, forecast_start[2] + duration // STEP_H)
            bridge_clear = all(truth.valid(cell, hour // STEP_H) for cell in (position, destination))
            if (
                bridge_clear
                and graph.timed_edge_is_feasible(forecast_start, forecast_end)
                and (hour + duration <= cfg["deadline_hours"])
            ):
                nxt, end = destination, hour + duration
                km += distance(truth, position, destination)
                loss = float(truth.edge_loss(origin_state, arrival)[0])
                violations += int(not truth.timed_edge_is_feasible(origin_state, arrival))
                switched = active_path is not None and path != active_path
                if switched:
                    switches += 1
                    last_switch = hour
                    other = active_path[1]
                    if other == destination:
                        event["switch_hindsight"] = "same_next_leg"
                    else:
                        alternate = (*other, arrival[2])
                        min_hours = distance(truth, position, other) / speed
                        if duration < min_hours or not truth.timed_edge_is_feasible(
                            origin_state, alternate
                        ):
                            event["switch_hindsight"] = "unassessable"
                        else:
                            delta = (
                                float(truth.edge_loss(origin_state, alternate)[0])
                                - loss
                                - cfg["switch_cost"]
                            )
                            event["switch_hindsight"] = (
                                "beneficial"
                                if delta > 1e-9
                                else "harmful"
                                if delta < -1e-9
                                else "neutral"
                            )
                suffix = path[1:]
                event["speed_kmh"] = distance(truth, position, destination) / duration
            else:
                event["status"] = "mandatory_safety_stop"
                event["triggers"].append("EXECUTION_GUARD_OR_VOYAGE_HORIZON")
        if nxt == position:
            waiting += end - hour
            r, c = position
            loss = (end - hour) * float(truth.grid.severity[0, hour // STEP_H, r, c])
        exposure += loss
        events.append(
            dict(
                event,
                next_position=nxt,
                end_hour=end,
                realized_exposure=loss,
                switched=switched,
                switch_cost=cfg["switch_cost"] if switched else 0.0,
            )
        )
        hour, position, previous_release = end, nxt, release
    result = {
        "completed": position == goal,
        "elapsed_hours": hour,
        "distance_km": km,
        "waiting_hours": waiting,
        "exposure": exposure,
        "switches": switches,
        "reviews": reviews,
        "violations": violations,
        "remaining_km": distance(truth, position, goal),
        "events": events,
    }
    return dict(result, loss=operational_loss(result, cfg, cfg["switch_cost"]))
