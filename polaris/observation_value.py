"""Finite-likelihood expected-loss VOI for simulated waypoint decisions."""

from datetime import datetime

import numpy as np


def usable_product(product, names, issue, decision, shape):
    """Accept only a coherent, released product with direct source lineage."""
    try:
        observed, released = (datetime.fromisoformat(product[k]) for k in ("observed", "released"))
        if any(t.utcoffset() is None for t in (observed, released, issue, decision)):
            return False
        if not issue <= observed <= released <= decision or product["source"] != "synthetic-direct":
            return False
        if "iceberg" in names:
            position = np.asarray(product["position"], dtype=float)
            if (
                position.shape != (2,)
                or not np.isfinite(position).all()
                or (abs(position) > 5_000_000).any()
            ):
                return False
        if "sic" in names:
            sic = np.asarray(product["sic"], dtype=float)
            if sic.shape != shape or not np.isfinite(sic).any() or np.isinf(sic).any():
                return False
            if ((sic[np.isfinite(sic)] < 0) | (sic[np.isfinite(sic)] > 1)).any():
                return False
    except (ValueError, KeyError, TypeError):
        return False
    return True


def binary_likelihood(bits, sensitivity, missing):
    """Return member × (negative, positive, unavailable) probabilities."""
    if not 0 <= sensitivity <= 1 or not 0 <= missing <= 1:
        raise ValueError("Observation probabilities must be in [0, 1]")
    positive = np.where(bits, sensitivity, 1 - sensitivity)
    return np.column_stack(
        ((1 - missing) * (1 - positive), (1 - missing) * positive, np.full(len(bits), missing))
    )


def exact_evsi(loss, likelihood, *, posterior_loss=None):
    """Uniform ensemble prior, deterministic Bayes decisions and exact outcome integration."""
    outcome_loss = [loss] * likelihood.shape[1] if posterior_loss is None else posterior_loss
    if (
        loss.ndim != 2
        or not loss.size
        or likelihood.ndim != 2
        or likelihood.shape[0] != loss.shape[1]
        or not np.isfinite(likelihood).all()
        or (likelihood < 0).any()
        or not np.allclose(likelihood.sum(axis=1), 1)
        or not np.isfinite(loss).all()
    ):
        raise ValueError("Invalid loss or observation probabilities")
    prior = float(loss.mean(axis=1).min())
    predictive = likelihood.mean(axis=0)
    decisions, effective, posterior = [], [], 0.0
    for i, probability in enumerate(predictive):
        weights = likelihood[:, i]
        if probability == 0:
            decisions.append(None)
            effective.append(None)
            continue
        weights = weights / weights.sum()
        scores = outcome_loss[i] @ weights
        selected = int(np.argmin(scores))
        decisions.append(selected)
        effective.append(float(1 / (weights @ weights)))
        posterior += float(probability * scores[selected])
    return dict(
        prior_loss=prior,
        posterior_loss=posterior,
        gross=prior - posterior,
        predictive=predictive.tolist(),
        actions=decisions,
        posterior_effective_members=effective,
    )


def sample_signal(bits, sensitivity, missing, rng):
    if rng.random() < missing:
        return None
    return tuple(int(bit) ^ int(rng.random() >= sensitivity) for bit in bits)


def choose_request(scores, policy, budget, spread_threshold, hazard_threshold):
    feasible = {k: s for k, s in scores.items() if s["cost"] <= budget}
    if policy == "V0" or not feasible:
        return None
    if policy == "V1":
        return "O1" if "O1" in feasible else None
    if policy == "V2":
        key = max(feasible, key=lambda k: feasible[k]["spread"])
        return key if feasible[key]["spread"] > spread_threshold else None
    if policy == "V3":
        return "O2" if "O2" in feasible and feasible["O2"]["hazard"] > hazard_threshold else None
    metric = "net_without_delay" if policy == "V4" else "net"
    key = max(feasible, key=lambda k: feasible[k][metric])
    return key if feasible[key][metric] > 1e-12 else None
