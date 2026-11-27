from dataclasses import replace

import numpy as np
import pytest

from polaris.data import config
from polaris.scenarios import build
from polaris.voi import CANDIDATES, ObservationTrial, candidate_measurement, condition, evaluate_policies
from polaris.voi_ablation import route_control, simulate_sic


def test_condition_weights_unequal_outcomes_and_keeps_member_alignment():
    exposures = np.array([[1., 2., 3., 6., 8.], [6., 7., 8., 2., 4.]])
    signals = np.array([0., 0., 0., 1., 1.])
    report, threshold, choices = condition(exposures, signals, .25)
    assert threshold == 0.
    assert choices == (0, 1)
    assert report["prior_expected_loss"] == 4.
    assert report["posterior_expected_loss"] == pytest.approx(.6 * 2 + .4 * 3)
    assert report["net_voi"] == pytest.approx(1.35)
    order = [4, 0, 3, 2, 1]
    permuted, _, outcomes = condition(exposures[:, order], signals[order], .25)
    assert outcomes == choices
    assert permuted == report


def test_empty_outcome_constant_signal_has_zero_gross_value():
    loss = np.array([[0., 10.], [9., 2.]])
    report, _, choices = condition(loss, np.ones(2), .1)
    assert choices == (0, 0)
    assert report["distinct_post_observation_actions"] == 1
    assert report["gross_voi"] == 0.
    assert report["net_voi"] == -.1


@pytest.mark.parametrize("cost, count, switch, net", [(1., 2, 1, 4.), (5., 0, 0, 0.), (6., 0, 0, 0.)])
def test_policy_buys_only_at_positive_net_value(cost, count, switch, net):
    losses = np.array([[0., 10.], [10., 0.]])
    trial = ObservationTrial(np.array([0., 1.]), np.array([1., 0.]), cost, 1.)
    report, _ = evaluate_policies(losses, losses[:, ::-1], {"reading": trial}, seed=4)
    policy = report["policies"]["decision_aware"]
    assert policy["observations"] == count
    assert policy["route_changes"] == switch
    assert policy["total_acquisition_cost"] == cost * count
    assert policy["mean_net_regret_reduction"] == net
    assert report["candidate_scores"]["reading"]["outcome_probabilities"] == (.5, .5)


def test_fitted_signal_can_lose_on_held_out_episodes_and_no_choice_has_no_cost():
    losses = np.array([[0., 10.], [10., 0.]])
    trial = ObservationTrial(np.array([0., 1.]), np.array([1., 0.]), 1., 1.)
    report, _ = evaluate_policies(losses, losses, {"reading": trial}, seed=4)
    policy = report["policies"]["decision_aware"]
    assert policy["mean_regret"] == 10.
    assert policy["mean_net_regret_reduction"] == -6.
    report, _ = evaluate_policies(losses, losses, {}, seed=4)
    assert all(p["observations"] == p["total_acquisition_cost"] == p["route_changes"] == 0
               for p in report["policies"].values())


def test_rejects_bad_fit_and_held_out_shapes():
    losses = np.ones((2, 4))
    for signal in (np.ones((4, 1)), np.array(1.), np.ones(3), np.full(4, np.nan)):
        with pytest.raises(ValueError, match="aligned"):
            condition(losses, signal, 1.)
    trial = ObservationTrial(np.ones(4), np.ones(5), 1., 1.)
    with pytest.raises(ValueError, match="Held-out"):
        evaluate_policies(losses, losses, {"reading": trial}, seed=4)
    with pytest.raises(ValueError, match="nonempty action axis"):
        evaluate_policies(losses, np.ones((3, 4)), {}, seed=4)


def test_measurement_catalog_checks_timing_and_sic_evidence():
    scenario = build(members=8)
    iceberg, central, _ = CANDIDATES
    for lead, feasible in ((0, False), (2, True)):
        measurement = candidate_measurement(central, scenario, lead)
        assert measurement is not None and measurement[1] is feasible
        np.testing.assert_array_equal(measurement[0], scenario.sic[:, 1, 7, 13])
    observed = scenario.observed_sic.copy()
    observed[7, 13] = np.nan
    measurement = candidate_measurement(central, replace(scenario, observed_sic=observed), 4)
    assert measurement is not None and not measurement[1]
    sic = scenario.sic.copy()
    sic[0, 1, 7, 13] = 1.01
    assert candidate_measurement(central, replace(scenario, sic=sic), 4) is None
    assert candidate_measurement(iceberg, replace(scenario, assess_icebergs=False), 4) is None
    assert candidate_measurement(replace(central, lead_hours=3), scenario, 4) is None


def test_route_controls_use_bounded_sic_and_can_abstain_when_cost_exceeds_signal():
    settings = config("voi_ablation")["synthetic_route_control"]
    strong, weak, dominant = settings["designs"]
    sic, _ = simulate_sic(strong, settings, 24, np.random.default_rng(4))
    assert 0 <= sic.min() <= sic.max() < .73
    weak_report, _ = route_control(weak, {**settings, "cost_multipliers": [1, 10]})
    assert all(weak_report["cost_sweep"]["1"]["oracle_counts"])
    assert weak_report["cost_sweep"]["1"]["policies"]["decision_aware"]["observations"] > 0
    assert weak_report["cost_sweep"]["10"]["policies"]["decision_aware"]["observations"] == 0
    dominant_report, _ = route_control(dominant, {**settings, "cost_multipliers": [1]})
    policies = dominant_report["cost_sweep"]["1"]["policies"]
    assert policies["none"]["mean_regret"] == 0.
    assert policies["decision_aware"]["observations"] == 0
    assert policies["maximum_uncertainty"]["mean_net_regret_reduction"] == pytest.approx(-.08)
