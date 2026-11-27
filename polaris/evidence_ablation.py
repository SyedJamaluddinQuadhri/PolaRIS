"""Matched synthetic C2 stress cases across the existing vessel profiles."""

from dataclasses import replace
from datetime import timedelta

import numpy as np

from polaris.data import Mode
from polaris.decision import evaluate
from polaris.evaluate import realize, synthetic_truths
from polaris.hazard import VESSELS, field, query
from polaris.quality import EXCLUDED_EVIDENCE_REASONS, FRESHNESS
from polaris.routing import Q, Route, RouteGraph, cvar, optimize
from polaris.scenarios import FIT_BLOCK_SPAN, LEADS, REGION, ScenarioSet, build


def observation_cases(initial: ScenarioSet) -> dict[str, ScenarioSet]:
    patch = build("withheld").missing
    barrier = np.zeros_like(patch)
    barrier[:, patch.shape[1] // 2] = True
    missing_members = initial.sic.copy()
    # At the diagnostic patch, point estimates still have at least 75% support.
    missing_members[:len(initial.member_ids) // 4, :, patch] = np.nan
    disagreements = initial.sic.copy()
    disagreements[:len(initial.member_ids) // 2, :, patch] = .02
    disagreements[len(initial.member_ids) // 2:, :, patch] = .56

    def variant(label: str, **changes) -> ScenarioSet:
        return replace(initial, id=f"{initial.id}-{label}", **changes)

    return {
        "fresh_corridor": initial,
        "sic_review_age": variant("sic-review-age", sic_age_h=np.full_like(
            initial.sic_age_h, FRESHNESS["sic"]["review_after_hours"] + 1)),
        "iceberg_review_age": variant("iceberg-review-age",
                                      iceberg_age_h=FRESHNESS["iceberg"]["review_after_hours"] + 1),
        "localized_observation_gap": variant("localized-observation-gap", missing=patch,
                                             observed_sic=np.where(patch, np.nan, initial.observed_sic)),
        "observation_barrier": variant("observation-barrier", missing=barrier,
                                      observed_sic=np.where(barrier, np.nan, initial.observed_sic)),
        "missing_sic_age": variant("missing-sic-age",
                                   sic_age_h=np.where(barrier, np.nan, initial.sic_age_h)),
        "severe_sic_age": variant("severe-sic-age", sic_age_h=np.full_like(
            initial.sic_age_h, FRESHNESS["sic"]["exclude_after_hours"] + 1)),
        "severe_iceberg_age": variant("severe-iceberg-age",
                                      iceberg_age_h=FRESHNESS["iceberg"]["exclude_after_hours"] + 1),
        "missing_iceberg_age": variant("missing-iceberg-age", iceberg_age_h=None),
        "complete_numerical_gap": variant("complete-numerical-gap",
                                          sic=np.where(barrier[None, None], np.nan, initial.sic)),
        "partial_numerical_patch": variant("partial-numerical-patch", sic=missing_members),
        "sic_member_disagreement": variant("sic-member-disagreement", sic=disagreements),
    }


def admissible_schedule(route: Route, graph: RouteGraph) -> bool:
    row, column, index = route.path[0]
    return graph.valid((row, column), index) and all(
        graph.timed_edge_is_feasible(start, end) for start, end in zip(route.path, route.path[1:])
    )


def evidence_report(settings: dict) -> dict:
    test_span = tuple(settings["test_block_span"])
    if not FIT_BLOCK_SPAN[1] <= test_span[0] < test_span[1] <= 96:
        raise ValueError("Use the reserved synthetic test blocks after the forecast fit period.")
    initial = build(seed=settings["seed"], members=settings["members"])
    cases = observation_cases(initial)
    depart = initial.issue_time + timedelta(hours=settings["departure_lead_hours"])
    # Every policy sees the same endpoints, joint forecast and synthetic truths for its case.
    start, goal = tuple(REGION["start"]), tuple(REGION["goal"])
    probe_column = initial.sic.shape[-1] // 2
    probe_bin = settings["departure_lead_hours"] // int(LEADS[1] - LEADS[0])
    results = []
    updates: dict[str, dict] = {}
    for vessel_id in settings["vessels"]:
        vessel = VESSELS[vessel_id]
        _, truths = synthetic_truths(initial, vessel, test_span)
        previous = field(initial, vessel)
        original: Route | None = None
        updates[vessel_id] = {}
        for label, scenario in cases.items():
            grid = field(scenario, vessel)
            strict_graph = RouteGraph(grid)
            route_results: dict[str, dict] = {}
            probe = query(grid, start[0], probe_column, probe_bin)
            for method, strict in (("B2", False), ("B3", True)):
                route = optimize(grid, start, goal, depart, strict=strict).get("balanced")
                if route is None:
                    route_results[method] = {"abstained": True}
                    continue
                unsupported = not admissible_schedule(route, strict_graph)
                exposures, violations = zip(*(realize(route, truth) for truth in truths), strict=True)
                public = route.public(grid, "balanced")
                route_results[method] = {
                    "abstained": False, "selected_evidence_ineligible_schedule": unsupported,
                    "public_mean_exposure": public["expected_exposure"],
                    "public_cvar_90": public["tail_exposure"],
                    "low_confidence_warning": "LOW_CONFIDENCE" in route.warnings,
                    "exclusion_reason_codes": sorted(EXCLUDED_EVIDENCE_REASONS.intersection(route.warnings)),
                    "warnings": route.warnings, "schedule": route.path,
                    "realized_exposure": exposures, "realized_mean_exposure": float(np.mean(exposures)),
                    "realized_cvar_90": cvar(np.asarray(exposures), Q),
                    "realized_constraint_violations": sum(violations),
                }
                if label == "fresh_corridor" and strict:
                    original = route
                if strict and unsupported:
                    raise RuntimeError("Evidence-aware optimizer emitted an ineligible schedule.")

            both = all(not route_results[method]["abstained"] for method in ("B2", "B3"))
            results.append({
                "case": label, "vessel": vessel_id, "scenario_set_id": scenario.id,
                "probe": {"cell": [probe["row"], probe["column"]], "valid_time": probe["valid_time"],
                          "status": probe["evidence"]["status"], "reason_codes": probe["evidence"]["reason_codes"],
                          "event_frequency": probe["event_frequency"],
                          "valid_members": probe["valid_member_count"],
                          "total_members": probe["total_member_count"]},
                "policies": route_results,
                "paired": {
                    "same_schedule": route_results["B2"]["schedule"] == route_results["B3"]["schedule"],
                    "B3_minus_B2_mean_exposure": route_results["B3"]["realized_mean_exposure"]
                    - route_results["B2"]["realized_mean_exposure"],
                    "B3_minus_B2_cvar_90": route_results["B3"]["realized_cvar_90"]
                    - route_results["B2"]["realized_cvar_90"],
                } if both else None,
            })

            if original is not None and label in {
                "sic_review_age", "iceberg_review_age", "localized_observation_gap", "observation_barrier",
                "missing_iceberg_age",
            }:
                trace, _ = evaluate(original, previous, grid, "balanced", explain=False)
                updates[vessel_id][label] = {
                    "decision": trace["decision"], "trigger_conditions": trace["trigger_conditions"],
                    "expected_delta": trace["expected_delta"], "tail_delta": trace["tail_delta"],
                }

    summary = {}
    for method in ("B2", "B3"):
        rows = [item["policies"][method] for item in results]
        selected = [row for row in rows if not row["abstained"]]
        unsupported_count = sum(row["selected_evidence_ineligible_schedule"] for row in selected)
        summary[method] = {
            "runs": len(rows), "selected": len(selected), "abstained": len(rows) - len(selected),
            "selected_evidence_ineligible": unsupported_count,
            "unsupported_selection_rate_all_runs": unsupported_count / len(rows),
            "unsupported_selection_rate_among_selected": unsupported_count / len(selected) if selected else None,
        }
    pairs = [item["paired"] for item in results if item["paired"] is not None]
    return {
        "mode": Mode.SYNTHETIC.value, "dataset_id": initial.dataset_id, "model_version": initial.model_version,
        "forecast_issue_time": initial.issue_time.isoformat(), "data_availability_cutoff": initial.issue_time.isoformat(),
        "departure_time": depart.isoformat(), "forecast_fit_block_span": FIT_BLOCK_SPAN,
        "configuration": settings, "objective": "balanced", "start": start, "goal": goal,
        "freshness_rules": FRESHNESS, "policy_summary": summary, "results": results, "replanning": updates,
        "paired_summary": {
            "joint_selections": len(pairs), "schedule_changes": sum(not row["same_schedule"] for row in pairs),
            "B3_minus_B2_mean_exposure": float(np.mean([row["B3_minus_B2_mean_exposure"] for row in pairs]))
            if pairs else None,
            "B3_minus_B2_mean_cvar_90": float(np.mean([row["B3_minus_B2_cvar_90"] for row in pairs]))
            if pairs else None,
        },
    }
