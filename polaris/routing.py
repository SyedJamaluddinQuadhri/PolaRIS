"""Time-expanded A* and full-path coherent scenario scoring."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from heapq import heappop, heappush
from math import ceil, hypot
from typing import Literal

import numpy as np

from polaris.data import config
from polaris.hazard import HazardField
from polaris.quality import EXCLUDED_EVIDENCE_REASONS, Quality, excluded_observation_cells
from polaris.scenarios import LEADS

Cell = tuple[int, int]
State = tuple[int, int, int]
RouteMode = Literal["fast", "safer", "fuel", "balanced"]
OBJECTIVES = config("objectives")
MODES: tuple[RouteMode, ...] = ("fast", "safer", "fuel", "balanced")
Q = OBJECTIVES["q"]
SCALES = np.asarray(list(OBJECTIVES["scales"].values()))
STEP_H = int(LEADS[1] - LEADS[0])
NEIGHBORS = ((-1, 0), (0, -1), (0, 1), (1, 0), (-1, -1), (-1, 1), (1, -1), (1, 1))


def cvar(losses: np.ndarray, q: float) -> float:
    """Exact equally weighted empirical upper-tail mean, including fractional mass."""
    loss = np.sort(np.asarray(losses, dtype=float))[::-1]
    if loss.ndim != 1 or not loss.size or not np.isfinite(loss).all() or not 0 <= q < 1:
        raise ValueError("CVaR requires finite scalar losses and 0 <= q < 1.")
    count = (1 - q) * loss.size
    full = int(count)
    remainder = count - full
    return float((loss[:full].sum() + (loss[full] * remainder if full < loss.size else 0)) / count)


def time_bin(grid: HazardField, when: datetime) -> int:
    if when.utcoffset() is None:
        raise ValueError("Departure must include a timezone offset.")
    position, remainder = divmod(when - grid.scenario.issue_time, timedelta(hours=STEP_H))
    if remainder or not 0 <= position < len(LEADS):
        raise ValueError("Departure must align with the two-hour forecast grid and available horizon.")
    return position


@dataclass(frozen=True)
class Edge:
    arrival: State
    km: float
    hours: float
    fuel: float
    loss: np.ndarray
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class Route:
    path: tuple[State, ...]
    depart: datetime
    distance: float
    eta: float
    fuel: float
    loss: np.ndarray
    warnings: tuple[str, ...]

    def score(self, mode: RouteMode, preference: float = 1, *, tail_multiplier: float = 1) -> float:
        weights = objective_weights(mode, preference)
        weights[4] *= tail_multiplier
        metrics = np.asarray([self.distance, self.eta, self.fuel, self.loss.mean(), cvar(self.loss, Q)])
        return float((metrics / SCALES) @ weights)

    def public(self, grid: HazardField, mode: RouteMode) -> dict:
        known = not EXCLUDED_EVIDENCE_REASONS.intersection(self.warnings)
        return {
            "mode": mode, "scenario_set_id": grid.scenario.id, "vessel_id": grid.vessel.id,
            "forecast_issue_time": grid.scenario.issue_time.isoformat(),
            "source_cutoff": grid.scenario.issue_time.isoformat(),
            "dataset_id": grid.scenario.dataset_id, "model_version": grid.scenario.model_version,
            "departs_at": self.depart.isoformat(),
            "arrives_at": (self.depart + timedelta(hours=self.eta)).isoformat(),
            "path": [
                {"row": y, "column": x, "x_m": float(grid.scenario.x_m[x]), "y_m": float(grid.scenario.y_m[y]),
                 "arrival_hours": int(LEADS[t]), "valid_time": (
                     grid.scenario.issue_time + timedelta(hours=int(LEADS[t]))).isoformat()}
                for y, x, t in self.path
            ],
            "distance_km": round(self.distance, 3), "eta_hours": self.eta,
            "fuel_index": round(float(self.fuel), 4),
            "expected_exposure": float(self.loss.mean()) if known else None,
            "tail_exposure": cvar(self.loss, Q) if known else None,
            "tail_level": Q,
            "losses_by_member": dict(zip(grid.scenario.member_ids, self.loss.tolist())) if known else None,
            "objective_score": self.score(mode, grid.vessel.risk_preference) if known else None,
            "warnings": list(self.warnings), "constraints_violated": [],
            "provenance": grid.scenario.provenance.value,
        }


def objective_weights(mode: RouteMode, preference: float) -> np.ndarray:
    weights = np.asarray(OBJECTIVES["weights"][mode], dtype=float)
    weights[3:] *= preference
    return weights


class RouteGraph:
    def __init__(self, grid: HazardField, strict: bool = True, static: bool = False):
        self.grid = grid
        self.strict = strict
        self.static = static
        self.x_m, self.y_m = grid.scenario.x_m, grid.scenario.y_m
        self.rows, self.columns = len(self.y_m), len(self.x_m)
        self.unassessed = excluded_observation_cells(grid.scenario)
        self.iceberg_center = grid.scenario.iceberg_m.mean(axis=0) if grid.scenario.assess_icebergs else None
        self.edge = lru_cache(maxsize=None)(self._edge)
        self.evidence = lru_cache(maxsize=None)(grid.evidence)

    def _hazard_time(self, index: int) -> int:
        return 0 if self.static else index

    def _warnings(self, state: State) -> set[str]:
        row, column, time = state
        evidence = self.evidence(row, column, self._hazard_time(time))
        warnings = set(evidence["reason_codes"])
        if evidence["status"] == Quality.LOW:
            warnings.add(Quality.LOW.value)
        return warnings

    def valid(self, cell: Cell, time: int) -> bool:
        r, c = cell
        if not (0 <= r < self.rows and 0 <= c < self.columns and 0 <= time < len(LEADS)):
            return False
        idx = (self._hazard_time(time), r, c)
        return not (
            self.grid.blocked_land[r, c] or self.grid.blocked_ice[idx] or self.grid.blocked_berg[idx]
            or not self.grid.complete[idx]
            or (self.strict and self.unassessed[r, c])
        )

    @staticmethod
    def edge_samples(origin: State, destination: State) -> tuple[State, ...]:
        y, x, start = origin
        dy, dx, end = destination
        duration = end - start
        samples = []
        for time in range(start, end + 1):
            elapsed_twice = 2 * (time - start)
            if elapsed_twice <= duration:
                samples.append((y, x, time))
            if elapsed_twice >= duration:
                samples.append((dy, dx, time))
        if y != dy and x != dx:
            # A diagonal also touches both orthogonal cells at the midpoint.
            for time in range(start + duration // 2, start + (duration + 1) // 2 + 1):
                samples.extend(((y, dx, time), (dy, x, time)))
        return tuple(samples)

    @staticmethod
    def exposure_samples(origin: State, destination: State) -> tuple[tuple[State, float], ...]:
        """Trapezoidal weights on occupied cells of the fixed forecast-bin schedule."""
        y, x, start = origin
        dy, dx, end = destination
        duration = end - start
        samples = [(origin, STEP_H / 2)]
        for t in range(start + 1, end):
            elapsed_twice = 2 * (t - start)
            if elapsed_twice == duration:
                samples.extend((((y, x, t), STEP_H / 2), ((dy, dx, t), STEP_H / 2)))
            else:
                cell = (y, x) if elapsed_twice < duration else (dy, dx)
                samples.append(((*cell, t), float(STEP_H)))
        samples.append((destination, STEP_H / 2))
        return tuple(samples)

    def edge_loss(self, origin: State, destination: State) -> np.ndarray:
        total = np.zeros(len(self.grid.scenario.member_ids))
        for (row, column, t), hours in self.exposure_samples(origin, destination):
            total += hours * self.grid.severity[:, self._hazard_time(t), row, column]
        return total

    def timed_edge_is_feasible(self, origin: State, destination: State) -> bool:
        """Check exclusions and nominal iceberg clearance on a fixed timed edge."""
        y, x, start = origin
        dy, dx, end = destination
        if not (0 <= start < end < len(LEADS)) or (dy - y, dx - x) not in NEIGHBORS:
            return False
        if any(not self.valid((r, c), t) for r, c, t in self.edge_samples(origin, destination)):
            return False
        iceberg_center = self.iceberg_center
        if iceberg_center is None:
            return True
        start_xy = np.array([self.x_m[x], self.y_m[y]])
        delta_xy = np.array([self.x_m[dx], self.y_m[dy]]) - start_xy
        duration = end - start
        # Both the vessel and the modeled iceberg move linearly within a forecast interval.

        def offset(time: int) -> np.ndarray:
            fraction = (time - start) / duration
            return start_xy + fraction * delta_xy - iceberg_center[self._hazard_time(time)]

        initial = offset(start)
        clearance_sq = (self.grid.vessel.clearance_km * 1000) ** 2
        for time in range(start + 1, end + 1):
            final = offset(time)
            change = final - initial
            squared = float(change @ change)
            closest = float(np.clip(-(initial @ change) / squared, 0, 1)) if squared else 0
            separation = initial + closest * change
            if float(separation @ separation) <= clearance_sq:
                return False
            initial = final
        return True

    def _edge(self, state: State, dest: Cell) -> Edge | None:
        y, x, time = state
        dy, dx = dest
        if not self.valid((y, x), time) or not (0 <= dy < self.rows and 0 <= dx < self.columns):
            return None
        distance = hypot(self.y_m[dy] - self.y_m[y], self.x_m[dx] - self.x_m[x]) / 1000
        start = self._hazard_time(time)
        # Increase the rounded travel time until the arrival field supports it.
        # The finite horizon bounds the number of iterations.
        bins = int(ceil(distance / (self.grid.vessel.speed_kmh * STEP_H)))
        while time + bins < len(LEADS):
            end = self._hazard_time(time + bins)
            if not self.grid.complete[end, dy, dx]:
                return None
            concentration = .5 * (self.grid.mean_sic[start, y, x] + self.grid.mean_sic[end, dy, dx])
            speed = self.grid.vessel.speed_kmh * (1 - .63 * concentration)
            required = int(ceil(distance / (speed * STEP_H)))
            if required <= bins:
                break
            bins = required
        else:
            return None
        arrival = time + bins
        endpoint = (dy, dx, arrival)
        if not self.timed_edge_is_feasible(state, endpoint):
            return None
        hours = float(bins * STEP_H)
        loss = self.edge_loss(state, endpoint)
        fuel = distance * self.grid.vessel.fuel_per_km * (
            1 + self.grid.vessel.ice_fuel_coefficient * concentration
        )
        warning_set = set()
        for sample in self.edge_samples(state, endpoint):
            warning_set.update(self._warnings(sample))
        return Edge((dy, dx, arrival), distance, hours, fuel, loss, tuple(sorted(warning_set)))

    def replay(self, cells: tuple[Cell, ...], depart: datetime) -> Route | None:
        time = time_bin(self.grid, depart)
        if not cells or not self.valid(cells[0], time):
            return None
        path = [(*cells[0], time)]
        loss = np.zeros(len(self.grid.scenario.member_ids))
        distance = hours = fuel = 0.
        warnings = self._warnings(path[0])
        for y, x in cells[1:]:
            if (y - path[-1][0], x - path[-1][1]) not in NEIGHBORS:
                raise ValueError("Route contains a nonadjacent step.")
            edge = self.edge(path[-1], (y, x))
            if edge is None:
                return None
            path.append(edge.arrival)
            distance += edge.km
            hours += edge.hours
            fuel += edge.fuel
            loss += edge.loss
            warnings.update(edge.warnings)
        return Route(tuple(path), depart, distance, hours, fuel, loss, tuple(sorted(warnings)))

    def shortest(self, start: Cell, goal: Cell, depart: datetime, w: np.ndarray,
                 *, heuristic: bool = True, member: int | None = None,
                 north_bias: float = 0.) -> Route | None:
        t = time_bin(self.grid, depart)
        if not self.valid(start, t):
            return None
        origin = (*start, t)
        costs = {origin: 0.}
        parents: dict[State, State] = {}

        def lower_bound(y: int, x: int) -> float:
            distance = hypot(
                self.y_m[goal[0]] - self.y_m[y], self.x_m[goal[1]] - self.x_m[x],
            ) / 1000
            return distance * (w[0] + w[1] / self.grid.vessel.speed_kmh +
                               w[2] * self.grid.vessel.fuel_per_km) if heuristic else 0.

        queue = [(lower_bound(*start), 0., origin)]
        while queue:
            _, cost, state = heappop(queue)
            if cost != costs[state]:
                continue
            y, x, _ = state
            if (y, x) == goal:
                path = [(y, x)]
                while state in parents:
                    state = parents[state]
                    path.append((state[0], state[1]))
                return self.replay(tuple(reversed(path)), depart)
            for dr, dc in NEIGHBORS:
                edge = self.edge(state, (y + dr, x + dc))
                if edge is None:
                    continue
                exposure = float(edge.loss[member] if member is not None else edge.loss.mean())
                step = w[0] * edge.km + w[1] * edge.hours + w[2] * edge.fuel + w[3] * exposure
                if north_bias:
                    row_fraction = (y + dr) / max(self.rows - 1, 1)
                    step += abs(north_bias) * (1 - row_fraction if north_bias > 0 else row_fraction)
                total = cost + step
                if total < costs.get(edge.arrival, float("inf")):
                    costs[edge.arrival] = total
                    parents[edge.arrival] = state
                    heappush(queue, (total + lower_bound(y + dr, x + dc), total, edge.arrival))
        return None


def _refine_waypoints(graph: RouteGraph, route: Route, mode: RouteMode) -> Route:
    """One sweep of single-cell substitutions, scored after replaying the complete route."""
    preference = graph.grid.vessel.risk_preference
    cells = [state[:2] for state in route.path]
    best_score = route.score(mode, preference)
    for i in range(1, len(cells) - 1):
        previous, current, following = cells[i - 1:i + 2]
        for dr, dc in NEIGHBORS:
            y, x = previous[0] + dr, previous[1] + dc
            if (y, x) in (current, cells[-1]) or (following[0] - y, following[1] - x) not in NEIGHBORS:
                continue
            # A different SIC can change all subsequent arrivals and edge constraints.
            trial = graph.replay((*cells[:i], (y, x), *cells[i + 1:]), route.depart)
            if trial is None:
                continue
            score = trial.score(mode, preference)
            if score < best_score - 1e-12:
                route, best_score = trial, score
                cells[i] = (y, x)
    return route


def route_candidates(graph: RouteGraph, start: Cell, goal: Cell, depart: datetime) -> tuple[Route, ...]:
    preference = graph.grid.vessel.risk_preference
    candidates: dict[tuple[State, ...], Route] = {}
    for mode in MODES:
        weight = objective_weights(mode, preference) / SCALES
        route = graph.shortest(start, goal, depart, weight)
        if route:
            candidates[route.path] = route
    if not candidates:
        return ()
    baseline = next(iter(candidates.values()))
    stress = int(np.argmax(baseline.loss))
    weights = objective_weights("balanced", preference) / SCALES
    weights[3] += weights[4]
    for member, bias in [(stress, 0.), (None, .011), (None, -.011), (None, 0.)]:
        route = graph.shortest(start, goal, depart, weights, member=member, north_bias=bias)
        if route:
            candidates[route.path] = route
    # The scalar searches already optimize objectives with no tail term. Refine
    # the other incumbents using joint member losses, keeping all original candidates.
    original = tuple(candidates.values())
    for mode in MODES:
        if objective_weights(mode, preference)[4] > 0:
            incumbent = min(original, key=lambda route: route.score(mode, preference))
            refined = _refine_waypoints(graph, incumbent, mode)
            candidates[refined.path] = refined
    return tuple(candidates.values())


def optimize(grid: HazardField, start: Cell, goal: Cell, depart: datetime,
             strict: bool = True, static: bool = False) -> dict[RouteMode, Route]:
    graph = RouteGraph(grid, strict, static)
    if static:
        route = graph.shortest(start, goal, depart, np.array([1., 0., 0., 5.]))
        return dict.fromkeys(MODES, route) if route else {}
    candidates = route_candidates(graph, start, goal, depart)
    if not candidates:
        return {}
    return {
        mode: min(candidates, key=lambda route: route.score(mode, grid.vessel.risk_preference))
        for mode in MODES
    }
