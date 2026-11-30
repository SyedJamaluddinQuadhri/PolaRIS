import json
from datetime import timedelta

import numpy as np
import pytest

from scripts.evaluate_c2_controlled import C1, age_at_issue, compare, episode, historical, template


@pytest.mark.parametrize("bad", [None, "malformed", "2024-09-01T00:00:00"])
def test_unknown_and_naive_clocks_are_excluded(bad):
    now = template("update").issue_time
    assert age_at_issue(bad, now.isoformat(), now) is None


def test_measured_age_respects_release_cutoff():
    now = template("update").issue_time
    observed = now - timedelta(hours=48)
    assert age_at_issue(observed.isoformat(), now.isoformat(), now) == 48
    assert age_at_issue(observed.isoformat(), (now + timedelta(seconds=1)).isoformat(), now) is None
    assert historical()["strict_joint"] == 0


def test_abstention_and_missing_lineage_are_separate():
    source = json.loads((C1 / "candidate_menu.json").read_text())
    menu = [tuple(tuple(cell) for cell in p) for p in source["paths"]["east_west/research"]]
    args = (np.random.SeedSequence(59), menu)
    gap = episode("late_release", *args)
    assert gap["decisions"]["B2"]["unsupported_reasons"] == ["SIC_TIME_UNSUPPORTED"]
    strict = gap["decisions"]["B3"]
    assert strict["loss"] is None and strict["status"] == "updated_evidence_required"
    lineage = episode("missing_forcing_metadata", np.random.SeedSequence(59), menu)
    assert lineage["decisions"]["B3"]["unsupported_reasons"] == ["FORCING_LINEAGE_UNSUPPORTED"]
    missing = episode("missing_forcing_numbers", np.random.SeedSequence(59), menu)
    assert not missing["physical_menu"]
    assert missing["decisions"]["B2"]["reasons"] == ["FORECAST_FORCING_UNAVAILABLE"]


def test_pairing_keeps_losses_missing_on_abstention_and_equal_coverage():
    def decision(loss):
        return dict(loss=loss, truth_feasible=True, cvar=loss)

    rows = [
        {"regime": "fixed", "decisions": {"B2": decision(1), "B3": decision(2)}},
        {"regime": "fixed", "decisions": {"B2": decision(7), "B3": decision(None)}},
    ]
    report = compare(rows)
    assert report["joint_count"] == 1
    assert report["paired_loss_B2_minus_B3"] == -1
    assert report["equal_coverage"][-1] == {"coverage": 0.5, "count": 1, "B2": 1.0, "B3": 2.0}
    assert report["abstention_cost_sensitivity"]["6"] == {"B2": 4.0, "B3": 4.0}
