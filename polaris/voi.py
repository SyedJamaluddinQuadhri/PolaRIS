"""Discrete simulated value of information over the candidate route set."""

from dataclasses import dataclass

import numpy as np

from polaris.routing import Route
from polaris.scenarios import LEADS, ScenarioSet


@dataclass(frozen=True)
class Candidate:
    id: str
    observation: str
    row: int | None
    column: int | None
    lead_hours: int
    acquisition_cost: float  # severity-hours equivalent


@dataclass(frozen=True)
class ObservationTrial:
    forecast: np.ndarray
    held_out: np.ndarray
    cost: float
    reference_scale: float


CANDIDATES = (
    Candidate("berg-northing", "Tracked iceberg projected northing", None, None, 2, .08),
    Candidate("sic-central", "Sea-ice concentration near central corridor", 7, 13, 2, .10),
    Candidate("sic-south", "Sea-ice concentration near southern corridor", 3, 13, 2, .10),
)


def samples(candidate: Candidate, sic: np.ndarray, iceberg: np.ndarray) -> np.ndarray:
    idx = candidate.lead_hours // int(LEADS[1])
    if candidate.row is None or candidate.column is None:
        return iceberg[:, idx, 1]
    return sic[:, idx, candidate.row, candidate.column]


def condition(losses: np.ndarray, values: np.ndarray, cost: float) -> tuple[dict, float, tuple[int, int]]:
    if (losses.ndim != 2 or losses.shape[1] != len(values) or not losses.size
            or not np.isfinite(losses).all() or not np.isfinite(values).all() or not np.isfinite(cost) or cost < 0):
        raise ValueError("VOI requires a route × scenario loss matrix aligned to possible observations.")
    median = float(np.median(values))
    low, high = values <= median, values > median
    original = losses.mean(axis=1)
    pre_index = int(np.argmin(original))
    actions = [pre_index, pre_index]
    updated = 0.
    for i, selection in enumerate((low, high)):
        if selection.any():
            conditional = losses[:, selection].mean(axis=1)
            actions[i] = int(np.argmin(conditional))
            updated += float(selection.mean() * conditional[actions[i]])
    pre_loss = float(original[pre_index])
    gross = max(0., pre_loss - updated)
    report = {"prior_expected_loss": pre_loss, "posterior_expected_loss": updated,
              "gross_voi": gross, "net_voi": gross - cost, "distinct_post_observation_actions": len(set(actions))}
    return report, median, (actions[0], actions[1])


def score_candidates(scenario: ScenarioSet, routes: list[Route], departure_hour: int) -> list[dict]:
    losses = np.stack([r.loss for r in routes])
    results = []
    for candidate in CANDIDATES:
        feasible = candidate.lead_hours <= departure_hour
        if candidate.row is not None and candidate.column is not None:
            feasible = feasible and not bool(scenario.missing[candidate.row, candidate.column])
        values = samples(candidate, scenario.sic, scenario.iceberg_m)
        if not np.isfinite(values).all():
            continue
        report, median, _ = condition(losses, values, candidate.acquisition_cost)
        results.append({
            **report, "id": candidate.id, "observation": candidate.observation,
            "row": candidate.row, "column": candidate.column, "lead_hours": candidate.lead_hours,
            "simulated_cost": candidate.acquisition_cost,
            "spread": float(values.std()), "split_median": median,
            "feasible": feasible, "recommended": feasible and report["net_voi"] > 0,
        })
    return sorted(results, key=lambda result: (bool(result["feasible"]), float(result["net_voi"])), reverse=True)


def evaluate_strategies(scenario: ScenarioSet, routes: list[Route], truth_arrays: tuple, realized: np.ndarray) -> dict:
    forecast_losses = np.stack([r.loss for r in routes])
    trials = {
        item.id: ObservationTrial(samples(item, scenario.sic, scenario.iceberg_m),
                                  samples(item, truth_arrays[0], truth_arrays[1]), item.acquisition_cost,
                                  30_000 if item.row is None else .10)
        for item in CANDIDATES
    }
    return compare_strategies(forecast_losses, realized, trials, seed=390)


def compare_strategies(forecast_losses: np.ndarray, realized: np.ndarray,
                       trials: dict[str, ObservationTrial], seed: int) -> dict:
    prior = int(np.argmin(forecast_losses.mean(axis=1)))
    conditions, scores = {}, {}
    for name, trial in trials.items():
        report, median, actions = condition(forecast_losses, trial.forecast, trial.cost)
        conditions[name] = (median, actions)
        scores[name] = report["net_voi"]
    names = list(trials)
    chosen = max(names, key=lambda name: scores[name])
    rng = np.random.default_rng(seed)
    widest = max(names, key=lambda name: trials[name].forecast.std() / trials[name].reference_scale)
    policies: dict[str, list[str | None]] = {
        "none": [None] * realized.shape[1],
        "random": [names[i] for i in rng.integers(0, len(names), size=(realized.shape[1],)).tolist()],
        "maximum_uncertainty": [widest] * realized.shape[1],
        "decision_aware": [chosen if scores[chosen] > 0 else None] * realized.shape[1],
    }
    oracle = realized.min(axis=0)
    baseline = realized[prior] - oracle
    results = {}
    for name, observations in policies.items():
        regret, costs = [], []
        for i, item in enumerate(observations):
            if item is None:
                regret.append(float(baseline[i]))
                costs.append(0.)
                continue
            median, decisions = conditions[item]
            value = trials[item].held_out[i]
            regret.append(float(realized[decisions[int(value > median)], i] - oracle[i]))
            costs.append(trials[item].cost)
        n = sum(item is not None for item in observations)
        results[name] = {"mean_regret": float(np.mean(regret)), "observations": n,
                         "total_acquisition_cost": sum(costs),
                         "mean_regret_including_cost": float(np.mean(regret) + np.mean(costs)),
                         "observation_counts": {key: observations.count(key) for key in names},
                         "regret_reduction_per_observation": float((baseline.sum() - sum(regret)) / n) if n else None}
    return results


def decision_control(settings: dict) -> dict:
    """Two route actions in a simulator with one hidden regime and three observation channels."""
    rng = np.random.default_rng(settings["seed"])

    def simulate(size: int):
        regime = rng.choice([-1., 1.], size=size)
        losses = np.stack([3. + 1.8 * regime, 3. - 1.8 * regime])
        observations = {
            "regime_signal": regime + rng.normal(0, .24, size),
            "weak_proxy": .25 * regime + rng.normal(0, .8, size),
            "high_variance_noise": rng.normal(0, 4, size),
        }
        return losses, observations

    forecast, signals = simulate(settings["fit_episodes"])
    truth, withheld = simulate(settings["test_episodes"])
    costs = {"regime_signal": .12, "weak_proxy": .08, "high_variance_noise": .08}
    trials = {name: ObservationTrial(signal, withheld[name], costs[name], 1.) for name, signal in signals.items()}
    return {
        "scope": "Simulated two-action mechanism check. Hidden regimes are independently drawn for fit and test.",
        "costs": costs,
        "policies": compare_strategies(forecast, truth, trials, seed=settings["seed"] + 1),
    }
