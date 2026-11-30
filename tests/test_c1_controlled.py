from collections import defaultdict
from datetime import timedelta

import numpy as np
import pytest

from polaris.hazard import VESSELS, field
from polaris.routing import cvar
from polaris.routing_validation import reference_cvar
from scripts.evaluate_c1_controlled import (
    OUT,
    SETTINGS,
    dependence,
    environment,
    pair_worlds,
    read,
    same_marginals,
    seed,
    selection_results,
    summarize,
    template,
)


def test_whole_member_pairing_and_signed_dependence():
    positive = environment(seed("forecast_seed", 1, 2), 96, 0.9, "update")
    negative = environment(seed("forecast_seed", 1, 2), 96, -0.8, "update")
    order = seed("permutation_seed", 1, 2).permutation(96)
    b = template("update")
    worlds = pair_worlds(b, positive, order, 1.3)
    b1, b2 = worlds["B1"], worlds["B2"]
    assert same_marginals(b1, b2)
    for field_name in ("iceberg_m", "wind_m_s", "current_m_s"):
        original = getattr(b2, field_name)
        permuted = getattr(b1, field_name)
        np.testing.assert_array_equal(np.diff(original[order], axis=1), np.diff(permuted, axis=1))
    assert dependence(b2)["sic__south_current"] > 0.65
    assert abs(dependence(b1)["sic__south_current"]) < 0.3
    opposing = pair_worlds(b, negative, order, 1)["B2"]
    # The signed coefficient controls the forcing driver. Drift also integrates
    # the history and adds iceberg-specific residual velocity.
    assert dependence(opposing)["sic__south_current"] < -0.6
    assert dependence(opposing)["sic__southward_drift"] < 0


def test_held_out_stream_is_separate_and_reproducible():
    actual = environment(seed("truth_seed", 0, 3), 1, 0.2, "initial")
    repeated = environment(seed("truth_seed", 0, 3), 1, 0.2, "initial")
    forecast = environment(seed("forecast_seed", 0, 3), 1, 0.2, "initial")
    np.testing.assert_array_equal(actual[0], repeated[0])
    assert not np.array_equal(actual[1], forecast[1])
    assert read(OUT.parent / "environmental_matching/counts.json")["strict"] == 0


def test_shared_candidate_and_paired_outcome():
    base = template("update")
    forecast = environment(seed("forecast_seed", 4, 0), SETTINGS["members"], 0.9, "update")
    worlds = pair_worlds(base, forecast, np.arange(SETTINGS["members"])[::-1], 1)
    vessel = VESSELS["research"]
    paths = read(OUT / "candidate_menu.json")["paths"]["east_west/research"]
    choices = selection_results(
        worlds,
        vessel,
        base.issue_time + timedelta(hours=2),
        [tuple(tuple(cell) for cell in p) for p in paths],
        [("reference", 72, 0)],
        field(base, vessel),
        defaultdict(list),
        {},
    )["reference"]
    assert choices["common_candidate_ids"]
    assert choices["same_route"]
    assert choices["delta"] == 0
    assert choices["forecast_feasible_counts"]["B1"] == choices["forecast_feasible_counts"]["B2"]
    assert {d["candidate"] for d in choices["decisions"].values()} <= set(
        choices["common_candidate_ids"]
    )


def test_episode_summary_retains_abstentions_and_diff_mean():
    def row(b1, b2):
        items = [
            {
                "realized_loss": v,
                "forecast_cvar": v,
                "distance_km": 1,
                "eta_hours": 2,
                "realized_violation": False,
            }
            for v in (0, b1, b2)
        ]
        return {
            "decisions": dict(zip(("B0", "B1", "B2"), items, strict=True)),
            "delta": b1 - b2,
            "same_route": b1 == b2,
        }

    report = summarize([row(3, 1), row(0, 1), row(1, 1), {"decisions": {}}], np.random.default_rng(3))
    assert report["paired"] == 3 and report["abstentions"] == 1
    assert report["mean_delta"] == pytest.approx(1 / 3)
    assert report["median_delta"] == 0
    assert report["disagreement"] == pytest.approx(2 / 3)
    assert report["b2_better"] == pytest.approx(1 / 3)
    assert report["b1_better"] == pytest.approx(1 / 3)
    assert report["paired_percentile_95"][0] < 0 < report["paired_percentile_95"][1]
    assert cvar(np.arange(24), 0.9) == pytest.approx(reference_cvar(np.arange(24), 0.9))
