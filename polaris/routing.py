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
from polaris.quality import Quality, assess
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
    elapsed = (when - grid.scenario.issue_time).total_seconds() / 3600
    position = elapsed / STEP_H
    if not 0 <= elapsed <= LEADS[-1] or not np.isclose(position, round(position)):
        raise ValueError("Departure must align with the two-hour forecast grid and available horizon.")
    return int(round(position))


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

    def score(self, mode: RouteMode, preference: float = 1) -> float:
        weights = objective_weights(mode, preference)
        metrics = np.asarray([self.distance, self.eta, self.fuel, self.loss.mean(), cvar(self.loss, Q)])
        return float((metrics / SCALES) @ weights)

    def public(self, grid: HazardField, mode: RouteMode) -> dict:
        known = "SIC_MISSING" not in self.warnings and "OUTSIDE_SENSOR_SCOPE" not in self.warnings
        return {
            "mode": mode, "scenario_set_id": grid.scenario.id, "vessel_id": grid.vessel.id,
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
        self.edge = lru_cache(maxsize=None)(self._edge)

    def _hazard_time(self, index: int) -> int:
        return 0 if self.static else index

    def valid(self, cell: Cell, time: int) -> bool:
        r, c = cell
        if not (0 <= r < self.rows and 0 <= c < self.columns):
            return False
        idx = (self._hazard_time(time), r, c)
        return not (
            self.grid.blocked_land[r, c] or self.grid.blocked_ice[idx] or self.grid.blocked_berg[idx]
            or (self.strict and self.grid.scenario.missing[r, c])
        )

    def _edge(self, state: State, dest: Cell) -> Edge | None:
        y, x, time = state
        dy, dx = dest
        if not self.valid((y, x), time) or not (0 <= dy < self.rows and 0 <= dx < self.columns):
            return None
        distance = hypot(self.y_m[dy] - self.y_m[y], self.x_m[dx] - self.x_m[x]) / 1000
        start = self._hazard_time(time)
        # Anticipate arrival using two fixed-point updates; conservative round-up gives
        # one common discrete schedule for all members and a reproducible ETA.
        bins = int(ceil(distance / (self.grid.vessel.speed_kmh * STEP_H)))
        for _ in range(2):
            end = self._hazard_time(min(time + bins, len(LEADS) - 1))
            concentration = .5 * (self.grid.mean_sic[start, y, x] + self.grid.mean_sic[end, dy, dx])
            speed = self.grid.vessel.speed_kmh * (1 - .63 * concentration)
            bins = max(bins, int(ceil(distance / (speed * STEP_H))))
        arrival = time + bins
        if arrival >= len(LEADS) or not self.valid(dest, arrival):
            return None
        end = self._hazard_time(arrival)
        # No land corner cutting. Edge contact at the cell corner includes both
        # orthogonal cells as support and exclusion checks.
        midpoint = time + bins // 2
        if y != dy and x != dx and (
            not self.valid((y, dx), midpoint) or not self.valid((dy, x), midpoint)
        ):
            return None
        if self.grid.scenario.assess_icebergs:
            path_ends = np.array([[self.x_m[x], self.y_m[y]], [self.x_m[dx], self.y_m[dy]]])
            positions = self.grid.scenario.iceberg_m[:, [start, end], :].mean(axis=0)
            offset, end_offset = path_ends - positions
            change = end_offset - offset
            squared = float(change @ change)
            closest = float(np.clip(-(offset @ change) / squared, 0, 1)) if squared else 0
            if np.linalg.norm(offset + closest * change) <= self.grid.vessel.clearance_km * 1000:
                return None
        hours = float(bins * STEP_H)
        loss = hours * .5 * (self.grid.severity[:, start, y, x] + self.grid.severity[:, end, dy, dx])
        fuel = distance * self.grid.vessel.fuel_per_km * (
            1 + self.grid.vessel.ice_fuel_coefficient * concentration
        )
        samples = [(y, x, start), (dy, dx, end)]
        if y != dy and x != dx:
            samples.extend([(y, dx, self._hazard_time(midpoint)), (dy, x, self._hazard_time(midpoint))])
        warning_set = set()
        for row, column, t in samples:
            evidence = assess(self.grid.scenario, row, column, t, float(self.grid.disagreement[t, row, column]))
            warning_set.update(evidence["reason_codes"])
            if evidence["status"] == Quality.LOW:
                warning_set.add(Quality.LOW.value)
        return Edge((dy, dx, arrival), distance, hours, fuel, loss, tuple(sorted(warning_set)))

    def replay(self, cells: tuple[Cell, ...], depart: datetime) -> Route | None:
        time = time_bin(self.grid, depart)
        if not cells or not self.valid(cells[0], time):
            return None
        path = [(*cells[0], time)]
        loss = np.zeros(len(self.grid.scenario.member_ids))
        distance = hours = fuel = 0.
        warnings: set[str] = set()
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
                    row_fraction = (y + dr) / (self.rows - 1)
                    step += abs(north_bias) * (1 - row_fraction if north_bias > 0 else row_fraction)
                total = cost + step
                if total < costs.get(edge.arrival, float("inf")):
                    costs[edge.arrival] = total
                    parents[edge.arrival] = state
                    heappush(queue, (total + lower_bound(y + dr, x + dc), total, edge.arrival))
        return None


def optimize(grid: HazardField, start: Cell, goal: Cell, depart: datetime,
             strict: bool = True, static: bool = False) -> dict[RouteMode, Route]:
    graph = RouteGraph(grid, strict, static)
    if static:
        route = graph.shortest(start, goal, depart, np.array([1., 0., 0., 5.]))
        return dict.fromkeys(MODES, route) if route else {}
    candidates: dict[tuple[State, ...], Route] = {}
    for mode in MODES:
        weight = objective_weights(mode, grid.vessel.risk_preference) / SCALES
        route = graph.shortest(start, goal, depart, weight)
        if route:
            candidates[route.path] = route
    if not candidates:
        return {}
    baseline = next(iter(candidates.values()))
    stress = int(np.argmax(baseline.loss))
    weights = objective_weights("balanced", grid.vessel.risk_preference) / SCALES
    weights[3] += weights[4]
    for member, bias in [(stress, 0.), (None, .011), (None, -.011), (None, 0.)]:
        route = graph.shortest(start, goal, depart, weights, member=member, north_bias=bias)
        if route:
            candidates[route.path] = route
    return {
        mode: min(candidates.values(), key=lambda route: route.score(mode, grid.vessel.risk_preference))
        for mode in MODES
    }
