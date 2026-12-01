"""Reproduce the integrated experiment, route reference, and linked historical evidence."""

import argparse
import gzip
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from polaris.data import ROOT, sha256, write_json
from polaris.routing import cvar
from scripts.evaluate_integrated import OUT, run


def read(path):
    return json.loads(path.read_text())


def verify(out):
    inputs = read(OUT / "input_manifest.json")
    for name, expected in inputs["sha256"].items():
        if sha256(ROOT / name) != expected:
            raise ValueError(f"Changed frozen input: {name}")
    run(out)
    for name in ("voyages.json.gz", "summary.json"):
        if sha256(out / name) != inputs["reference"][name]:
            raise ValueError(f"Offline replay mismatch: {name}")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.benchmark_route_optimization",
            "--output",
            str(out / "exact.json"),
        ],
        check=True,
    )
    exact = read(out / "exact.json")
    prior = read(OUT.parent / "c1_controlled/routing_benchmark.json")
    for a, b in zip(exact["cases"], prior["cases"], strict=True):
        if {k: v for k, v in a.items() if k != "timing"} != {
            k: v for k, v in b.items() if k != "timing"
        }:
            raise ValueError("Exact-reference results changed")
    metrics = [obj for case in exact["cases"] for obj in case["objectives"].values()]
    feasible = [m for m in metrics if m["exact_found"]]
    comparisons = dict(
        feasibility_agreement=sum(m["exact_found"] == m["approximate_found"] for m in metrics),
        comparisons=len(metrics),
        feasible=len(feasible),
        matched=sum(m["relative_gap"] < 1e-9 for m in feasible),
        worst_relative_gap=max(m["relative_gap"] for m in feasible),
    )
    counts = read(OUT.parent / "environmental_matching/counts.json")
    write_json(
        out / "audit.json",
        dict(route_reference=comparisons, historical=counts, matching_artifacts=inputs["reference"]),
    )
    subprocess.run(
        [sys.executable, "-m", "scripts.benchmark_integrated", "--output", str(out / "scaling.json")],
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "tests/test_integrated.py",
            "tests/test_sequential.py",
            "tests/test_observation_value.py",
            "tests/test_api.py",
            "tests/test_evidence_routing.py",
        ],
        check=True,
    )
    for module, target in (
        ("integrated_sensitivity", "vessel_sensitivity.json"),
        ("verify_historical_forecasts", "historical"),
    ):
        subprocess.run(
            [sys.executable, "-m", "scripts." + module, "--output", str(out / target)], check=True
        )
    if sha256(out / "historical/metrics.json") != sha256(
        OUT.parent / "forecast_verification/metrics.json"
    ):
        raise ValueError("Historical verification changed")
    if sha256(out / "vessel_sensitivity.json") != inputs["reference"]["vessel_sensitivity.json"]:
        raise ValueError("Vessel replication changed")
    rows = json.loads(gzip.decompress((out / "voyages.json.gz").read_bytes()))
    strata = []
    for family in dict.fromkeys(row["family"] for row in rows):
        family_rows = [row for row in rows if row["family"] == family]
        for system in family_rows[0]["systems"]:
            trips = [row["systems"][system] for row in family_rows]
            loss = np.array([t["total"] for t in trips])
            strata.append(
                dict(
                    family=family,
                    system=system,
                    episodes=len(trips),
                    mean=float(loss.mean()),
                    empirical_cvar90=cvar(loss, 0.9),
                    requests=sum(bool(t["observation"].get("request")) for t in trips),
                    mean_operational_cost=float(np.mean([t["total"] - t["exposure"] for t in trips])),
                    completed=sum(t["completed"] for t in trips),
                )
            )
    write_json(out / "strata.json", strata)
    summary = read(out / "summary.json")
    lines = [
        "# Integrated held-out voyage results",
        "",
        summary["category"],
        "",
        "| System | Mean loss | Completed | Reviews | Switches | Requests | CVaR90 | Comparator minus S5 (95% interval) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, row in summary["systems"].items():
        d = summary["comparator_minus_S5"][name]
        lo, hi = d["ci95"]
        lines.append(
            f"| {name} | {row['mean']:.4f} | {row['completed']}/{summary['episodes']} | {row['reviews']} | {row['switches']} | {row['requests']} | {row['cvar90']:.4f} | {d['mean']:+.4f} [{lo:+.4f}, {hi:+.4f}] |"
        )
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(comparisons, "verified", len(inputs["sha256"]), "input hashes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    directory = parser.parse_args().output.resolve()
    if directory == OUT.resolve() or OUT.resolve() in directory.parents:
        parser.error("Choose an output directory outside the archived integrated results.")
    verify(directory)
