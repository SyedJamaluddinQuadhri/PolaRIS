"""Discrete simulated value of information over the candidate route set."""

from dataclasses import dataclass
from time import perf_counter_ns

import numpy as np

from polaris.quality import missing_sic_observation, valid_sic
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
NET_VALUE_TOLERANCE = 1e-12


def samples(candidate: Candidate, sic: np.ndarray, iceberg: np.ndarray) -> np.ndarray:
    idx = candidate.lead_hours // int(LEADS[1])
    if candidate.row is None or candidate.column is None:
        return iceberg[:, idx, 1]
    return sic[:, idx, candidate.row, candidate.column]


def condition(losses: np.ndarray, values: np.ndarray, cost: float) -> tuple[dict, float, tuple[int, int]]:
    if (losses.ndim != 2 or values.ndim != 1 or losses.shape[1] != values.size or not losses.size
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


def candidate_measurement(candidate: Candidate, scenario: ScenarioSet, departure_hour: int
                          ) -> tuple[np.ndarray, bool] | None:
    """Return a finite simulated signal and whether it can arrive before the decision."""
    row, column = candidate.row, candidate.column
    if candidate.lead_hours not in LEADS or (row is None) != (column is None):
        return None
    if row is None and not scenario.assess_icebergs:
        return None
    if (row is not None and column is not None
            and not (0 <= row < scenario.sic.shape[2] and 0 <= column < scenario.sic.shape[3])):
        return None
    values = samples(candidate, scenario.sic, scenario.iceberg_m)
    if not np.isfinite(values).all():
        return None
    feasible = candidate.lead_hours <= departure_hour
    if row is not None and column is not None:
        if not valid_sic(values).all():
            return None
        feasible = feasible and not (
            scenario.land[row, column] or missing_sic_observation(
                scenario.observed_sic[row, column], scenario.missing[row, column],
            )
        )
    return values, bool(feasible)


def score_candidates(scenario: ScenarioSet, routes: tuple[Route, ...] | list[Route],
                     departure_hour: int) -> list[dict]:
    if not routes:
        return []
    losses = np.stack([r.loss for r in routes])
    results = []
    for candidate in CANDIDATES:
        measurement = candidate_measurement(candidate, scenario, departure_hour)
        if measurement is None:
            continue
        values, feasible = measurement
        report, median, _ = condition(losses, values, candidate.acquisition_cost)
        results.append({
            **report, "id": candidate.id, "observation": candidate.observation,
            "row": candidate.row, "column": candidate.column, "lead_hours": candidate.lead_hours,
            "simulated_cost": candidate.acquisition_cost,
            "spread": float(values.std()), "split_median": median,
            "feasible": feasible, "recommended": feasible and report["net_voi"] > NET_VALUE_TOLERANCE,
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
    """Return the original metrics for the frozen evaluation pipeline."""
    evaluation, _ = evaluate_policies(forecast_losses, realized, trials, seed)
    keys = ("mean_regret", "observations", "total_acquisition_cost", "mean_regret_including_cost",
            "observation_counts", "regret_reduction_per_observation")
    return {name: {key: metrics[key] for key in keys} for name, metrics in evaluation["policies"].items()}


def evaluate_policies(forecast_losses: np.ndarray, realized: np.ndarray,
                      trials: dict[str, ObservationTrial], seed: int) -> tuple[dict, dict]:
    """Fit on forecast members, then score fixed policies on separate realized episodes."""
    if (forecast_losses.ndim != 2 or realized.ndim != 2 or forecast_losses.shape[0] != realized.shape[0]
            or not forecast_losses.size or not realized.size
            or not np.isfinite(forecast_losses).all() or not np.isfinite(realized).all()):
        raise ValueError("Fit and realized losses require the same nonempty action axis and finite losses.")
    prior = int(np.argmin(forecast_losses.mean(axis=1)))
    start = perf_counter_ns()
    candidates = {}
    for name, trial in trials.items():
        if (trial.held_out.shape != (realized.shape[1],) or not np.isfinite(trial.held_out).all()
                or not np.isfinite(trial.reference_scale) or trial.reference_scale <= 0):
            raise ValueError("Held-out signals must align with realized episodes and scales must be positive.")
        report, median, actions = condition(forecast_losses, trial.forecast, trial.cost)
        high_probability = float((trial.forecast > median).mean())
        candidates[name] = {
            **report, "split_median": median, "conditional_actions": actions,
            "outcome_probabilities": (1 - high_probability, high_probability),
            "normalized_spread": float(trial.forecast.std() / trial.reference_scale), "cost": trial.cost,
        }
    fit_ms = (perf_counter_ns() - start) / 1e6
    start = perf_counter_ns()
    names = list(trials)
    best = max(names, key=lambda name: candidates[name]["net_voi"], default=None)
    chosen = best if best is not None and candidates[best]["net_voi"] > NET_VALUE_TOLERANCE else None
    rng = np.random.default_rng(seed)
    widest = max(names, key=lambda name: candidates[name]["normalized_spread"], default=None)
    episodes = realized.shape[1]
    policies: dict[str, list[str | None]] = {
        "none": [None] * episodes,
        "random": [names[i] for i in rng.integers(0, len(names), size=(episodes,)).tolist()]
        if names else [None] * episodes,
        "maximum_uncertainty": [widest] * episodes,
        "decision_aware": [chosen] * episodes,
    }
    choices_ms = (perf_counter_ns() - start) / 1e6
    oracle = realized.min(axis=0)
    baseline = realized[prior] - oracle
    results, times = {}, {}
    for name, observations in policies.items():
        start = perf_counter_ns()
        regret, costs, selected = [], [], []
        for i, item in enumerate(observations):
            action, cost = prior, 0.
            if item is not None:
                fitted = candidates[item]
                high = int(trials[item].held_out[i] > fitted["split_median"])
                action = fitted["conditional_actions"][high]
                cost = trials[item].cost
            selected.append(action)
            regret.append(float(realized[action, i] - oracle[i]))
            costs.append(cost)
        n = sum(item is not None for item in observations)
        savings = baseline - regret
        results[name] = {
            "mean_regret": float(np.mean(regret)), "observations": n,
            "total_acquisition_cost": sum(costs),
            "mean_regret_including_cost": float(np.mean(regret) + np.mean(costs)),
            "observation_counts": {key: observations.count(key) for key in names},
            "regret_reduction_per_observation": float((baseline.sum() - sum(regret)) / n) if n else None,
            "mean_gross_regret_reduction": float(savings.mean()), "mean_net_regret_reduction": float(
                np.mean(savings - costs)),
            "route_changes": sum(action != prior for action in selected),
            "episode_actions": selected,
        }
        times[name] = (perf_counter_ns() - start) / 1e6
    return {"prior_action": prior, "candidate_scores": candidates, "policies": results}, {
        "fit_candidates_ms": fit_ms, "construct_choices_ms": choices_ms, "evaluate_policies_ms": times,
    }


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
