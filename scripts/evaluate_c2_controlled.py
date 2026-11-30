"""Registered matched-menu evidence ablation with independent simulated truths."""

import argparse
import csv
import json
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from polaris.coupling_ablation import select_path
from polaris.data import ROOT, config, sha256, write_json
from polaris.evaluate import realize
from polaris.evidence_ablation import admissible_schedule
from polaris.hazard import VESSELS, field
from polaris.quality import EXCLUDED_EVIDENCE_REASONS, FRESHNESS
from polaris.routing import LEADS, Q, RouteGraph, cvar
from polaris.routing_validation import exact_case, reference_cvar
from scripts.evaluate_c1_controlled import OUT as C1
from scripts.evaluate_c1_controlled import environment, template

CFG = config("c2_controlled")
REGISTRATION = ROOT / "configs/c2_controlled.json"
OUT = C1.parent / "c2_controlled"


def age_at_issue(observed, released, issue):
    try:
        valid, available = map(datetime.fromisoformat, (observed, released))
    except (TypeError, ValueError):
        return None
    if any(t.utcoffset() is None for t in (valid, available, issue)) or not valid <= available <= issue:
        return None
    return (issue - valid).total_seconds() / 3600


def evidence(base, regime, rng):
    actual = regime
    if regime == "random_quality":
        actual = str(rng.choice(["fresh", "severe_age"]))
    sic_hours, berg_hours = {
        "review_age": (48, 60),
        "boundary_age": (110, 85),
        "severe_age": (130, 105),
        "multiple": (155, 120),
    }.get(actual, (7, 10))

    def stamp(hours):
        return (base.issue_time - timedelta(hours=hours)).isoformat()

    sic_obs, sic_release = stamp(sic_hours), stamp(1)
    berg_obs, berg_release = stamp(berg_hours), stamp(1)
    if actual == "unknown_clock":
        sic_obs = "malformed"
    if actual == "late_release":
        sic_release = (base.issue_time + timedelta(hours=1)).isoformat()
    if actual in ("missing_berg", "multiple"):
        berg_obs = None
    metadata = {
        "mechanism": actual,
        "sic_observed": sic_obs,
        "sic_released": sic_release,
        "berg_observed": berg_obs,
        "berg_released": berg_release,
        "sic_provenance": actual
        if actual in ("partial_metadata", "quality_flag", "derived_sic")
        else "direct",
        "forcing_lineage": actual not in ("missing_forcing_metadata", "multiple"),
        "conflict": actual if "conflict" in actual or actual == "contradiction" else "agreement",
    }
    missing = np.zeros_like(base.missing)
    if actual == "local_gap":
        missing[7:10, 11:14] = True
    if actual in ("missing_sic", "quality_flag", "derived_sic", "multiple", "high_hazard_low_quality"):
        missing[:] = True
    return metadata, missing


def audit_reasons(route, missing, metadata, sic_age, berg_age):
    reasons = []
    if sic_age is None or sic_age > 120:
        reasons.append("SIC_TIME_UNSUPPORTED")
    if berg_age is None or berg_age > 96:
        reasons.append("ICEBERG_TIME_UNSUPPORTED")
    if any(
        missing[y, x]
        for a, b in zip(route.path, route.path[1:])
        for y, x, _ in RouteGraph.edge_samples(a, b)
    ):
        reasons.append("SIC_COVERAGE_UNSUPPORTED")
    if metadata["sic_provenance"] != "direct":
        reasons.append("SIC_LINEAGE_UNSUPPORTED")
    if not metadata["forcing_lineage"]:
        reasons.append("FORCING_LINEAGE_UNSUPPORTED")
    if metadata["conflict"] in ("strong_conflict", "contradiction"):
        reasons.append("SOURCE_CONFLICT_UNRESOLVED")
    return reasons


def disposition(physical, selected, reasons):
    if selected:
        return "route_with_caution" if reasons else "route_recommended"
    return "updated_evidence_required" if physical else "no_forecast_feasible_menu_route"


def episode(regime, rng, menu):
    b = template("update")
    streams = [np.random.default_rng(s) for s in rng.spawn(3)]
    sic, berg, wind, current = environment(streams[0], CFG["members"], CFG["rho"], "update")
    truth_sic, truth_berg, truth_wind, truth_current = environment(streams[1], 1, CFG["rho"], "update")
    if regime.startswith("high_hazard"):
        sic, truth_sic = (np.clip(a + 0.2, 0, 1) for a in (sic, truth_sic))
    md, missing = evidence(b, regime, streams[2])
    sa = age_at_issue(md["sic_observed"], md["sic_released"], b.issue_time)
    ba = age_at_issue(md["berg_observed"], md["berg_released"], b.issue_time)
    if regime == "missing_forcing_numbers":
        wind[:] = np.nan
    members = tuple(f"forecast-{i}" for i in range(CFG["members"]))
    forecast = replace(
        b,
        method="coupled",
        calibration="synthetic-only",
        member_ids=members,
        sic=sic,
        iceberg_m=berg,
        wind_m_s=wind,
        current_m_s=current,
        observed_sic=np.where(missing, np.nan, b.observed_sic),
        missing=missing,
        sic_age_h=np.full_like(b.sic_age_h, np.nan if sa is None else sa),
        iceberg_age_h=ba,
    )
    vessel = VESSELS[CFG["vessel"]]
    grid = field(forecast, vessel)
    truth = field(
        replace(b, sic=truth_sic, iceberg_m=truth_berg, wind_m_s=truth_wind, current_m_s=truth_current),
        vessel,
    )
    graph = RouteGraph(grid, strict=False)
    strict = RouteGraph(grid)
    depart = b.issue_time + timedelta(hours=CFG["departure_hours"])
    routes = {}
    for i, cells in enumerate(menu):
        route = graph.replay(cells, depart)
        if route is not None and LEADS[route.path[-1][2]] <= CFG["horizon_hours"]:
            routes[str(i)] = route
    audit = {k: audit_reasons(r, missing, md, sa, ba) for k, r in routes.items()}
    decisions = {}
    verified = {}
    for policy, thresholds in zip(
        ("B2", "B3", "tighter", "looser"), [None, *CFG["thresholds"]], strict=True
    ):
        if policy == "B3":
            options = {k: r for k, r in routes.items() if admissible_schedule(r, strict)}
        elif thresholds is None:
            options = routes
        else:
            options = {
                k: r
                for k, r in routes.items()
                if sa is not None
                and ba is not None
                and sa <= thresholds[0]
                and ba <= thresholds[1]
                and "SIC_COVERAGE_UNSUPPORTED" not in audit[k]
            }
        if not options:
            reasons = sorted(
                {c for r in routes.values() for c in r.warnings if c in EXCLUDED_EVIDENCE_REASONS}
                | {c for labels in audit.values() for c in labels}
            )
            if not routes:
                reasons = [
                    "FORECAST_FORCING_UNAVAILABLE"
                    if regime == "missing_forcing_numbers"
                    else "NO_PHYSICALLY_FEASIBLE_MENU_ROUTE"
                ]
            decisions[policy] = {
                "status": disposition(routes, False, reasons),
                "reasons": reasons,
                "loss": None,
            }
            continue
        k, score = select_path(options, vessel.risk_preference, 1)
        route = options[k]
        if k not in verified:
            verified[k] = realize(route, truth)
        loss, violation = verified[k]
        tail = cvar(route.loss, Q)
        if not np.isclose(tail, reference_cvar(route.loss, Q), rtol=0, atol=1e-10):
            raise ValueError("Whole-route tail mismatch")
        caution = list(route.warnings)
        quiet = {"LARGE_TRACKED_ICEBERGS_ONLY"}
        if md["conflict"] != "agreement":
            caution.append(md["conflict"])
        decisions[policy] = {
            "route": k,
            "path": route.path,
            "status": disposition(routes, True, set(caution) - quiet or audit[k]),
            "reasons": sorted(set(caution) - quiet),
            "unsupported_reasons": audit[k],
            "objective": score,
            "cvar": tail,
            "loss": loss,
            "truth_feasible": not violation,
        }
    return {
        "metadata": md,
        "sic_age": sa,
        "berg_age": ba,
        "physical_menu": list(routes),
        "audit_supported_menu": [k for k in routes if not audit[k]],
        "decisions": decisions,
    }


def mean(values):
    return float(np.mean(values)) if len(values) else None


def measure(rows, policy):
    routes = [r["decisions"][policy] for r in rows]
    accepted = [d for d in routes if d["loss"] is not None]
    unsupported = sum(bool(d["unsupported_reasons"]) for d in accepted)
    return {
        "availability": len(accepted) / len(rows),
        "abstention": 1 - len(accepted) / len(rows),
        "unsupported_per_episode": unsupported / len(rows),
        "unsupported_per_selection": unsupported / len(accepted) if accepted else None,
        "conditional_loss": mean([d["loss"] for d in accepted]),
        "realized_feasible": mean([d["truth_feasible"] for d in accepted]),
        "unsupported_count": unsupported,
        "opportunity_missed": sum(
            d["loss"] is None and bool(r["audit_supported_menu"])
            for d, r in zip(routes, rows, strict=True)
        ),
        "status_counts": dict(Counter(d["status"] for d in routes)),
    }


def compare(rows):
    b2, b3 = ([r["decisions"][p] for r in rows] for p in ("B2", "B3"))
    chosen = np.array([[d["loss"] is not None for d in ds] for ds in (b2, b3)])
    unsupported = np.array([[bool(d.get("unsupported_reasons")) for d in ds] for ds in (b2, b3)])
    joint = chosen.all(axis=0)
    delta = np.array(
        [a["loss"] - b["loss"] if paired else 0.0 for a, b, paired in zip(b2, b3, joint, strict=True)]
    )
    rng = np.random.default_rng(CFG["bootstrap_seed"])
    samples = np.concatenate(
        [
            rng.choice(
                [i for i, r in enumerate(rows) if r["regime"] == regime], (5000, count), replace=True
            )
            for regime, count in Counter(r["regime"] for r in rows).items()
        ],
        axis=1,
    )

    def interval(values):
        return np.quantile(values, [0.025, 0.975]).tolist() if len(values) else None

    support = joint[samples].sum(axis=1)
    loss = delta[samples].sum(axis=1)[support > 0] / support[support > 0]
    coverage_grid = []
    for fraction in (0.25, 0.5, 0.75, 1):
        n = max(1, int(min(chosen.sum(axis=1)) * fraction))
        if n > min(chosen.sum(axis=1)):
            continue
        result = {"coverage": n / len(rows), "count": n}
        for method, ds in zip(("B2", "B3"), (b2, b3), strict=True):
            ranked = sorted((d for d in ds if d["loss"] is not None), key=lambda d: d["cvar"])
            result[method] = mean([d["loss"] for d in ranked[:n]])
        coverage_grid.append(result)
    return {
        "joint_count": int(joint.sum()),
        "paired_loss_B2_minus_B3": mean(delta[joint]),
        "paired_loss_ci": interval(loss),
        "availability_difference_ci": interval(
            (chosen[1].astype(int) - chosen[0])[samples].mean(axis=1)
        ),
        "unsupported_difference_ci": interval(
            (unsupported[0].astype(int) - unsupported[1])[samples].mean(axis=1)
        ),
        "abstention_ci": {
            p: interval(1 - selection[samples].mean(axis=1))
            for p, selection in zip(("B2", "B3"), chosen, strict=True)
        },
        "equal_coverage": coverage_grid,
        "abstention_cost_sensitivity": {
            str(cost): {
                p: mean([cost if d["loss"] is None else d["loss"] for d in ds])
                for p, ds in zip(("B2", "B3"), (b2, b3), strict=True)
            }
            for cost in (1, 3, 6, 10)
        },
        "b2_only": {
            "count": int((chosen[0] & ~chosen[1]).sum()),
            "feasible_in_truth": sum(
                a["truth_feasible"]
                for a, paired in zip(b2, chosen[0] & ~chosen[1], strict=True)
                if paired
            ),
            "loss": mean(
                [a["loss"] for a, only in zip(b2, chosen[0] & ~chosen[1], strict=True) if only]
            ),
        },
    }


def historical():
    ledger = C1.parent / "historical_issues.csv"
    with ledger.open() as source:
        rows = list(csv.DictReader(source))
    ages = Counter()
    for row in rows:
        if not row["sic_available_at"]:
            ages["unavailable"] += 1
            continue
        age = age_at_issue(
            row["sic_valid_end"], row["sic_available_at"], datetime.fromisoformat(row["issue_utc"])
        )
        if age is None or not np.isclose(age, float(row["sic_age_hours"]), atol=1e-5, rtol=0):
            raise ValueError("Historical SIC metadata cannot reproduce archived age")
        ages["excluded" if age > 120 else "review" if age > 24 else "fresh"] += 1
    counts = json.loads((C1.parent / "environmental_matching/counts.json").read_text())
    return {
        "label": "RETROSPECTIVE EVIDENCE AUDIT",
        "ages": dict(ages),
        "strict_joint": counts["strict"],
        "ledger_sha256": sha256(ledger),
    }


def run(stage, directory):
    menu_path = C1 / "candidate_menu.json"
    menu = [
        tuple(tuple(c) for c in path)
        for path in json.loads(menu_path.read_text())["paths"][f"{CFG['corridor']}/{CFG['vessel']}"]
    ]
    fit_path = directory / "development.json"
    if stage == "evaluation":
        lock = json.loads(fit_path.read_text())
        if lock["config_sha256"] != sha256(REGISTRATION) or lock["menu_sha256"] != sha256(menu_path):
            raise ValueError("Development lock does not match experiment")
    rows = []
    limits = [FRESHNESS[source]["exclude_after_hours"] for source in ("sic", "iceberg")]
    if (
        Q != CFG["cvar"]
        or CFG["development_seed"] == CFG["evaluation_seed"]
        or limits != CFG["thresholds"][0]
    ):
        raise ValueError("Frozen tail or seed setting differs")
    n = CFG[f"{stage}_per_regime"]
    for i, regime in enumerate(CFG["regimes"]):
        for j in range(n):
            item = episode(regime, np.random.SeedSequence([CFG[f"{stage}_seed"], i, j]), menu)
            rows.append(dict(episode=[i, j], regime=regime, **item))
    policies = ("B2", "B3", "tighter", "looser")
    summary = {p: measure(rows, p) for p in policies}
    result = dict(
        label=CFG["label"],
        episodes=rows,
        summary=summary,
        config_sha256=sha256(REGISTRATION),
        menu_sha256=sha256(menu_path),
    )
    if stage == "development":
        result["selected"] = min(
            policies[1:],
            key=lambda p: (
                summary[p]["unsupported_count"] + summary[p]["opportunity_missed"],
                policies.index(p),
            ),
        )
    else:
        result.update(
            contrasts=compare(rows),
            selected_development=lock["selected"],
            historical=historical(),
            by_regime={
                regime: {p: measure([r for r in rows if r["regime"] == regime], p) for p in policies}
                for regime in CFG["regimes"]
            },
        )
        spec = config("evidence_routing")["exact_fixtures"][4]
        result["exact"] = {
            p: exact_case(spec, strict=p == "B3", evidence_gap=True) for p in ("B2", "B3")
        }
    directory.mkdir(parents=True, exist_ok=True)
    write_json(directory / ("results.json" if stage == "evaluation" else "development.json"), result)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("development", "evaluation"))
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    run(args.stage, args.output)
