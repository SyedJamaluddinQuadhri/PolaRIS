"""Paired historical SIC-only evidence-policy comparison on the frozen route schedule."""

from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean

import pandas as pd
import xarray as xr

from polaris.data import ROOT, Mode, config, sha256
from polaris.evidence_ablation import admissible_schedule
from polaris.historical_eligibility import checked, read_json, route_evidence
from polaris.issued_sic import cached_vintages, choose_record
from polaris.quality import EXCLUDED_EVIDENCE_REASONS
from polaris.retrospective_routes import (
    DATASET_ID,
    OBJECTIVES,
    endpoint_checks,
    observe_path,
    release_aligned_offset,
    sic_only_grid,
    training_corridor,
    validate_issue_index,
)
from polaris.routing import SCALES, Cell, RouteGraph, RouteMode, objective_weights


def choose(graph: RouteGraph, start: Cell, goal: Cell, issue: datetime, mode: RouteMode):
    codes = set()
    for cell in (start, goal):
        if not graph.valid(cell, 0):
            reasons = set(endpoint_checks(graph, cell)["failure_codes"])
            codes.update(reasons if graph.strict else reasons - EXCLUDED_EVIDENCE_REASONS)
    if codes:
        return None, sorted(codes)
    weights = objective_weights(mode, graph.grid.vessel.risk_preference) / SCALES
    # This is the deterministic historical solver: the single member's mean and tail coincide.
    weights[3] += weights[4]
    route = graph.shortest(start, goal, issue, weights)
    return route, [] if route is not None else ["NO_FEASIBLE_TIMED_PATH"]


def summarize(rows: list[dict]) -> dict:
    if not rows:
        raise ValueError("A policy comparison needs attempted decisions.")
    policies = {}
    for method in ("B2", "B3"):
        selected = [r[method] for r in rows if r[method]["selected"]]
        unsupported = sum(r["unsupported"] for r in selected)
        policies[method] = {
            "attempts": len(rows), "selected": len(selected), "abstained": len(rows) - len(selected),
            "unsupported_selections": unsupported, "unsupported_per_attempt": unsupported / len(rows),
            "unsupported_per_selection": unsupported / len(selected) if selected else None,
            "selected_with_low_confidence_warning": sum("LOW_CONFIDENCE" in r["warnings"] for r in selected),
            "selected_with_exclusion_warning": sum(bool(EXCLUDED_EVIDENCE_REASONS.intersection(r["warnings"]))
                                                   for r in selected),
            "selected_with_verification": sum(r["realized"]["realized_sic_exposure_index_hours"] is not None
                                              for r in selected),
            "abstention_reasons_overlapping": dict(Counter(
                code for r in rows for code in r[method]["abstention_reasons"])),
        }
    paired = [r for r in rows if r["B2"]["selected"] and r["B3"]["selected"]]
    verified = [r for r in paired if all(r[m]["realized"]["realized_sic_exposure_index_hours"] is not None
                                         for m in ("B2", "B3"))]
    return {
        "policies": policies,
        "unsupported_rate_difference_B3_minus_B2": (
            policies["B3"]["unsupported_per_attempt"] - policies["B2"]["unsupported_per_attempt"]),
        "discordant_unsupported_B2_only": sum(bool(r["B2"]["unsupported"]) and not r["B3"]["unsupported"]
                                              for r in rows),
        "discordant_unsupported_B3_only": sum(bool(r["B3"]["unsupported"]) and not r["B2"]["unsupported"]
                                              for r in rows),
        "jointly_selected": len(paired), "jointly_verified": len(verified),
        "excluded_from_paired_outcomes": len(rows) - len(verified),
        "distinct_verified_issue_dates": len({r["issued_at"][:10] for r in verified}),
        "same_verified_schedule": sum(r["B2"]["path"] == r["B3"]["path"] for r in verified),
        "mean_paired_observed_exposure_difference_B3_minus_B2": mean(
            r["B3"]["realized"]["realized_sic_exposure_index_hours"]
            - r["B2"]["realized"]["realized_sic_exposure_index_hours"] for r in verified) if verified else None,
        "mean_paired_eta_hours_difference_B3_minus_B2": mean(
            r["B3"]["eta_hours"] - r["B2"]["eta_hours"] for r in verified) if verified else None,
    }


def historical_policy_report(root: Path = ROOT) -> dict:
    archive = root / "data/archive"
    pins = read_json(root / "data/evaluation/scientific_validation/eligibility_summary.json")["archive_checksums"]
    manifest = read_json(checked(archive / "nrt_source_manifest.json", pins["nrt_source_manifest.json"]))
    index = pd.read_csv(checked(archive / "nrt_issue_index.csv", pins["nrt_issue_index.csv"]))
    with xr.open_dataset(checked(archive / "nrt_sic_cube.nc", manifest["cube"]["sha256"]), engine="h5netcdf") as src:
        days, products, sources = cached_vintages(src, manifest)
        cube = src.load()
    validate_issue_index(index, days, products, sources)
    offset, _ = release_aligned_offset(index, sources)
    corridors = dict(config("region")["nrt_route_corridors"])
    control = training_corridor(cube, index)
    if control is None:
        raise ValueError("The training-selected control in the frozen protocol could not be reproduced.")
    corridors["training-selected-control"] = control
    frozen = route_evidence(archive, root / "data/evaluation/phase2")
    rows = []
    for clock in (timedelta(0), offset):
        for stamp in index[index.split == "test"].issued_at:
            issue = datetime.fromisoformat(stamp) + clock
            i = choose_record(sources, issue)
            graphs = {}
            if i is not None:
                grid = sic_only_grid(cube, pd.Timestamp(days[i]), sources[i].valid_at, issue, products[i]["sha256"])
                graphs = {m: RouteGraph(grid, strict=(m == "B3")) for m in ("B2", "B3")}
            for name, endpoints in corridors.items():
                start, goal = tuple(endpoints["start"]), tuple(endpoints["goal"])
                for mode in OBJECTIVES:
                    row = {"issued_at": issue.isoformat(), "corridor": name, "objective": mode,
                           "sic_valid_at": sources[i].valid_at.isoformat() if i is not None else None,
                           "sic_available_at": products[i]["used_available_at"] if i is not None else None,
                           "sic_sha256": products[i]["sha256"] if i is not None else None}
                    # Both decisions are fixed before examining any verifying observations.
                    decisions = {m: choose(graphs[m], start, goal, issue, mode) if graphs
                                 else (None, ["NO_ELIGIBLE_SIC_VINTAGE"]) for m in ("B2", "B3")}
                    reference = frozen[issue][name, mode]
                    for method, (route, reasons) in decisions.items():
                        public = route.public(graphs[method].grid, mode) if route is not None else None
                        realized = observe_path(route, cube, graphs[method].grid.vessel.ice_limit) if route else None
                        unsupported = not admissible_schedule(route, graphs["B3"]) if route else None
                        if method == "B3" and (unsupported or reference.get("forecast") != public
                                               or reference.get("realized") != realized
                                               or row["sic_sha256"] != reference.get("input_sha256")):
                            raise ValueError(f"Strict replay disagrees with the frozen case at {issue}, {name}, {mode}.")
                        row[method] = {
                            "selected": route is not None, "abstention_reasons": reasons,
                            "unsupported": unsupported, "warnings": list(route.warnings) if route else [],
                            "public_expected_exposure": public["expected_exposure"] if public else None,
                            "path": route.path if route else None, "eta_hours": route.eta if route else None,
                            "realized": realized,
                        }
                    rows.append(row)
    return {"protocol": "historical-c2-sic-v1", "mode": Mode.REALISTIC, "dataset": DATASET_ID,
            "vessel": "ice-capable", "cells": corridors, "objectives": OBJECTIVES, "split": "test",
            "protocol_sha256": sha256(root / "docs/SCIENTIFIC_VALIDATION_PROTOCOL.md"),
            "source_manifest_sha256": pins["nrt_source_manifest.json"], "cube_sha256": manifest["cube"]["sha256"],
            "by_clock": {hour: summarize([r for r in rows if r["issued_at"][11:13] == hour])
                         for hour in sorted({r["issued_at"][11:13] for r in rows})},
            "by_corridor": {c: summarize([r for r in rows if r["corridor"] == c]) for c in corridors},
            "overall": summarize(rows), "cases": rows}
