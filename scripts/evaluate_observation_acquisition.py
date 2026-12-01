"""Preregistered sequential synthetic observation-acquisition evaluation."""

import argparse
import json
from collections import Counter
from dataclasses import replace
from datetime import timedelta
from itertools import product
from pathlib import Path
from time import perf_counter

import numpy as np

from polaris.data import ROOT, config, sha256, write_json
from polaris.decision import cells
from polaris.hazard import field
from polaris.observation_value import (
    binary_likelihood,
    choose_request,
    exact_evsi,
    sample_signal,
    usable_product,
)
from polaris.routing import RouteGraph, time_bin
from polaris.sequential import distance, plan, voyage
from scripts.evaluate_sequential import CFG as NAV
from scripts.evaluate_sequential import world

CFG = config("phase7_voi")
REGISTRATION = ROOT / "configs/phase7_voi.json"
OUT = ROOT / "data/evaluation/scientific_validation/observation_acquisition"
POLICIES = tuple(f"V{i}" for i in range(6))
SIGNALS = {"sic": 0.1, "iceberg": 30_000, "wind": 2.0, "current": 0.1}


def feature(scenario, lead, name):
    if name == "sic":
        return np.nanmean(scenario.sic[:, lead, :, :], axis=(1, 2))
    if name == "iceberg":
        return scenario.iceberg_m[:, lead, 1]
    data = scenario.wind_m_s if name == "wind" else scenario.current_m_s
    return data[:, lead, 1]


def outcomes(names, member_values, sensitivity, missing):
    bits = [values > np.median(values) for values in member_values]
    labels = list(product((0, 1), repeat=len(names)))
    channels = [binary_likelihood(b, sensitivity, 0.0) for b in bits]
    probabilities = [
        (1 - missing) * np.prod([c[:, y] for c, y in zip(channels, label, strict=True)], axis=0)
        for label in labels
    ]
    return labels, np.column_stack([*probabilities, np.full(len(bits[0]), missing)])


def refreshed(graph, names, hours, measured=None):
    s = graph.grid.scenario
    changes = {}
    if "sic" in names:
        surface = s.sic.mean(axis=0)[0] if measured is None else measured
        changes.update(
            observed_sic=surface, missing=s.land.copy(), sic_age_h=np.full_like(s.sic_age_h, hours)
        )
    if "iceberg" in names:
        changes["iceberg_age_h"] = hours
    return RouteGraph(field(replace(s, **changes), graph.grid.vessel)) if changes else graph


def route_matrix(graph, paths, now, current, goal):
    # Wait contributes a finite terminal proxy for unresolved navigation opportunities.
    remaining = distance(graph, current, goal)
    wait = NAV["incomplete_cost"] + NAV["remaining_cost_per_km"] * remaining
    by_path = [graph.replay(path, now) for path in paths]
    return by_path, np.stack(
        [
            *(r.loss if r else np.full(len(graph.grid.scenario.member_ids), wait + 1) for r in by_path),
            np.full(len(graph.grid.scenario.member_ids), wait),
        ]
    )


def estimate(graph, paths, position, goal, now, family):
    _, initial = route_matrix(graph, paths, now, position, goal)
    lead = time_bin(graph.grid, now)
    local = graph.grid.severity[:, lead, position[0], position[1]]
    if not np.isfinite(local).all():
        return {}
    scores = {}
    for key, action in CFG["actions"].items():
        names = action["field"].split("+")
        values = [feature(graph.grid.scenario, lead, name) for name in names]
        if any(not np.isfinite(v).all() for v in values):
            continue
        labels, likelihood = outcomes(names, values, action["sensitivity"], action["missing"])
        candidate = refreshed(graph, names, 0)
        _, restored = route_matrix(candidate, paths, now, position, goal)
        pure = exact_evsi(initial, likelihood)
        immediate = exact_evsi(initial, likelihood, posterior_loss=[restored] * len(labels) + [initial])
        cost = action["cost"] * (3 if family == "expensive" else 1)
        delay = action["delay_h"] + (4 if family == "late" else 0)
        later = now + timedelta(hours=delay)
        _, waiting = route_matrix(graph, paths, later, position, goal)
        _, delivered = route_matrix(refreshed(graph, names, delay), paths, later, position, goal)
        delayed = exact_evsi(initial, likelihood, posterior_loss=[delivered] * len(labels) + [waiting])
        delay_cost = delay * (float(local.mean()) + NAV["wait_cost_per_hour"])
        scores[key] = dict(
            cost=cost,
            delay_h=delay,
            delay_proxy=delay_cost,
            gross=pure["gross"],
            gross_with_support=immediate["gross"],
            net_without_delay=immediate["gross"] - cost,
            net=delayed["gross"] - cost - delay_cost,
            posterior=delayed,
            spread=max(float(v.std() / SIGNALS[n]) for v, n in zip(values, names, strict=True)),
            hazard=float(initial.mean(axis=1).min()),
            thresholds=[float(np.median(v)) for v in values],
            names=names,
            likelihood=likelihood,
            labels=labels,
        )
    return scores


class Acquisition:
    """One held-vessel opportunity. Only the service function can see verifying truth."""

    def __init__(self, policy, family, service, thresholds, timings):
        self.policy = policy
        self.family = family
        self.service = service
        self.thresholds = thresholds
        self.timings = timings
        self.record = {"status": "no_opportunity"}
        self.pending = None
        self.used = False

    def __call__(self, release, current, goal, now, hour, suffix):
        if self.pending is not None:
            ready, issued, selected, scores, paths = self.pending
            if hour < ready:
                return "awaiting_observation", None, None
            self.pending = None
            score = scores[selected]
            action = CFG["actions"][selected]
            signal, product = self.service(selected, issued, ready, score, action)
            self.record.update(outcome=None if signal is None else list(signal), decision_hour=hour)
            if signal is None:
                self.record["status"] = "observation_unavailable"
                return None
            if release is None or release.graph is None:
                self.record["status"] = "forecast_unavailable_at_delivery"
                return None
            issue = now - timedelta(hours=hour - issued)
            if not usable_product(
                product, score["names"], issue, now, release.graph.grid.scenario.land.shape
            ):
                self.record["status"] = "observation_rejected"
                return None
            self.record["provenance"] = {k: product[k] for k in ("source", "observed", "released")}
            idx = score["labels"].index(signal)
            weights = score["likelihood"][:, idx]
            if release.graph.grid.scenario.member_ids != score["member_ids"] or weights.sum() <= 0:
                self.record["status"] = "posterior_unavailable"
                return None
            graph = refreshed(release.graph, score["names"], hour - issued, product["sic"])
            routes, losses = route_matrix(graph, paths, now, current, goal)
            best = int(np.argmin(losses @ (weights / weights.sum())))
            self.record.update(
                status="observation_applied",
                route_change=best < len(routes)
                and routes[best] is not None
                and cells(routes[best]) != suffix,
            )
            if best == len(routes) or routes[best] is None:
                self.record["status"] = "observation_insufficient"
                return "updated_evidence_required", None, None
            self.record["updated_route"] = cells(routes[best])
            self.record["evidence_after"] = list(routes[best].warnings)
            return "observation_route_accepted", graph, routes[best]

        limits = CFG["opportunity"]
        if self.used or not limits["earliest_hour"] <= hour <= limits["latest_hour"]:
            return None
        self.used = True
        if release is None or release.graph is None or self.family == "outage":
            self.record["status"] = "service_unavailable"
            return None
        if limits["maximum_requests"] != 1:
            raise ValueError("This experiment models one observation request")
        start = perf_counter()
        graph = release.graph
        try:
            physical = RouteGraph(graph.grid, strict=False)
            paths = set(cells(r) for r in plan(physical, current, goal, now, {}))
            if suffix:
                paths.add(suffix)
            paths = sorted(paths)
            scores = estimate(graph, paths, current, goal, now, self.family)
            scores = {
                k: dict(s, member_ids=graph.grid.scenario.member_ids)
                for k, s in scores.items()
                if hour + s["delay_h"] < NAV["deadline_hours"]
            }
        except TimeoutError:
            self.record["status"] = "estimator_timed_out"
            return None
        self.timings.append(perf_counter() - start)
        selected = choose_request(scores, self.policy, limits["budget"], *self.thresholds)
        self.record = dict(
            status="no_request",
            request=selected,
            opportunity_hour=hour,
            opportunity_utc=now.isoformat(),
            forecast_issue=release.issued_hour,
            forecast_available=release.available_hour,
            position=current,
            budget=limits["budget"],
            candidate_routes=paths,
            scores={
                k: {a: v for a, v in row.items() if a not in ("likelihood", "labels", "member_ids")}
                for k, row in scores.items()
            },
        )
        if selected is None:
            return None
        chosen = scores[selected]
        ready = hour + chosen["delay_h"]
        self.record.update(
            status="awaiting_observation",
            cost=chosen["cost"],
            observed_hour=hour,
            release_hour=ready,
            release_utc=(now + timedelta(hours=chosen["delay_h"])).isoformat(),
        )
        self.pending = ready, hour, selected, scores, paths
        return "awaiting_observation", None, None


def service_factory(truth, seed, family):
    def service(selected, hour, ready, score, action):
        rng = np.random.default_rng(np.random.SeedSequence([*seed, int(selected[-1])]))
        scenario = truth.grid.scenario
        lead = hour // 2
        bits = [
            int(feature(scenario, lead, name)[0] > threshold)
            for name, threshold in zip(score["names"], score["thresholds"], strict=True)
        ]
        unreliable = family == "unreliable"
        signal = sample_signal(
            bits,
            0.55 if unreliable else action["sensitivity"],
            0.45 if unreliable else action["missing"],
            rng,
        )
        return signal, dict(
            source="synthetic-direct",
            sic=scenario.sic[0, lead].copy(),
            position=scenario.iceberg_m[0, lead],
            observed=(scenario.issue_time + timedelta(hours=hour)).isoformat(),
            released=(scenario.issue_time + timedelta(hours=ready)).isoformat(),
        )

    return service


def run_trip(policy, family, releases, truth, seed, thresholds, timings, cache):
    acquire = Acquisition(policy, family, service_factory(truth, seed, family), thresholds, timings)
    trip = voyage("R1", releases, truth, NAV, 0.035, cache, observation=acquire, strict_periodic=True)
    trip["observation"] = acquire.record
    trip["loss_with_acquisition"] = trip["loss"] + acquire.record.get("cost", 0.0)
    return trip


def aggregate(rows):
    def costs(policy):
        return np.array([row["policies"][policy]["loss_with_acquisition"] for row in rows])

    summaries = {}
    paired = {}
    rng = np.random.default_rng(CFG["seeds"]["bootstrap"])
    for p in POLICIES:
        trips = [row["policies"][p] for row in rows]
        records = [t["observation"] for t in trips]
        accepted = [r for r in records if r.get("request")]
        summaries[p] = {
            "loss": float(costs(p).mean()),
            "completed": sum(t["completed"] for t in trips),
            "requests": len(accepted),
            "no_request": len(trips) - len(accepted),
            "types": dict(Counter(r["request"] for r in accepted)),
            "statuses": dict(Counter(r["status"] for r in records)),
            "observation_route_changes": sum(bool(r.get("route_change")) for r in accepted),
            "mean_estimated_net_requested": float(
                np.mean([r["scores"][r["request"]]["net"] for r in accepted])
            )
            if accepted
            else None,
            **{
                f"mean_{k}": float(np.mean([t[k] for t in trips]))
                for k in ("elapsed_hours", "distance_km", "waiting_hours", "exposure")
            },
        }
        d = costs("V0") - costs(p)
        blocks = [np.flatnonzero([row["family"] == name for row in rows]) for name in CFG["families"]]
        sample = np.concatenate([rng.choice(b, size=(5000, len(b))) for b in blocks if len(b)], axis=1)
        paired[p] = dict(
            mean=float(d.mean()),
            median=float(np.median(d)),
            interval95=np.quantile(d[sample].mean(axis=1), [0.025, 0.975]).tolist(),
            better=int((d > 1e-9).sum()),
            worse=int((d < -1e-9).sum()),
            tied=int((abs(d) <= 1e-9).sum()),
        )
    return summaries, paired


def run(stage, out):
    lock_path = out / "development.json"
    if stage == "heldout":
        lock = json.loads(lock_path.read_text())
        if lock["config_sha256"] != sha256(REGISTRATION):
            raise ValueError("Experiment registration changed")
        thresholds = tuple(lock["thresholds"])
    fits: dict[str, list[float]] = {k: [] for k in ("spread_0.15", "spread_0.4", "hazard_2", "hazard_4")}
    rows = []
    timings: list[float] = []
    for i, (family, scenario) in enumerate(CFG["families"].items()):
        for j in range(CFG[f"{stage}_per_family"]):
            seed = [CFG["seeds"][stage], i, j]
            truth, releases = world(scenario, np.random.SeedSequence(seed))
            cache: dict = {}
            if stage == "development":
                for label, losses in fits.items():
                    name, value = label.split("_")
                    controls = (float(value), 4.0) if name == "spread" else (0.4, float(value))
                    p = "V2" if name == "spread" else "V3"
                    t = run_trip(p, family, releases, truth, seed, controls, timings, cache)
                    losses.append(t["loss_with_acquisition"])
                continue
            rows.append(
                dict(
                    episode=f"{i}-{j}",
                    family=family,
                    seed=seed,
                    policies={
                        p: run_trip(p, family, releases, truth, seed, thresholds, timings, cache)
                        for p in POLICIES
                    },
                )
            )
    out.mkdir(parents=True, exist_ok=True)
    if stage == "development":
        means = {k: float(np.mean(v)) for k, v in fits.items()}
        selected = [
            float(min((k for k in means if k.startswith(n)), key=means.__getitem__).split("_")[1])
            for n in ("spread", "hazard")
        ]
        write_json(
            lock_path,
            dict(thresholds=selected, mean_development_loss=means, config_sha256=sha256(REGISTRATION)),
        )
        print("Selected", selected)
        return
    summary, paired = aggregate(rows)
    sensitivity = {
        str(c): {
            p: float(
                np.mean(
                    [
                        r["policies"][p]["loss"] + c * r["policies"][p]["observation"].get("cost", 0.0)
                        for r in rows
                    ]
                )
            )
            for p in POLICIES
        }
        for c in (0, 1, 2)
    }
    write_json(
        out / "results.json",
        dict(
            label=CFG["label"],
            config_sha256=sha256(REGISTRATION),
            lock_sha256=sha256(lock_path),
            summary=summary,
            paired=paired,
            cost_sensitivity=sensitivity,
            exact_controls={
                k: exact_evsi(np.array([[0.0, 2.0], [2.0, 0.0]]), binary_likelihood([False, True], v, 0))
                for k, v in (("perfect", 1.0), ("uninformative", 0.5))
            },
            episodes=rows,
        ),
    )
    write_json(
        out / "runtime.json",
        dict(
            number=len(timings),
            median_ms=float(np.median(timings) * 1000),
            p95_ms=float(np.quantile(timings, 0.95) * 1000),
        ),
    )
    print(json.dumps(dict(summary=summary, paired=paired), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("development", "heldout"))
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    run(args.stage, args.output)
