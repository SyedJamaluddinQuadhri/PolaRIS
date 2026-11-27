"""Compare the installed optimizer with bounded enumeration and time fresh graph searches."""

import argparse
import gc
import json
from datetime import timedelta
from pathlib import Path
from statistics import median
from time import perf_counter

from polaris.data import ROOT, config, sha256, write_json
from polaris.hazard import VESSELS, field
from polaris.routing import optimize
from polaris.routing_validation import exact_case, exact_fixture
from polaris.scenarios import ISSUE, build


def measure(grid, start, goal, depart, repeats):
    samples = []
    for _ in range(repeats):
        gc.collect()
        begin = perf_counter()
        routes = optimize(grid, start, goal, depart)
        samples.append(perf_counter() - begin)
    return {"seconds": samples, "median_seconds": median(samples), "feasible_modes": list(routes)}


def run():
    settings = config("route_optimization")
    archived = config("evidence_routing")["exact_fixtures"]
    cases = []
    for spec in archived + settings["additional_exact_fixtures"]:
        result = exact_case(spec)
        grid = exact_fixture(spec)
        result["timing"] = measure(grid, result["start"], result["goal"], ISSUE, settings["timing_repeats"])
        cases.append(result)

    region = config("region")
    demo = measure(field(build(), VESSELS["research"]), tuple(region["start"]), tuple(region["goal"]),
                   ISSUE + timedelta(hours=4), settings["timing_repeats"])
    return {
        "mode": "synthetic-fixture", "configuration": settings, "archived_case_count": len(archived),
        "routing_sha256": sha256(ROOT / "polaris/routing.py"), "issue_time": ISSUE.isoformat(),
        "cases": cases, "regional_demo_timing": demo,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, results)
    archived_cases = results["cases"][:results["archived_case_count"]]
    frozen = json.loads((ROOT / "data/evaluation/phase5/routing_validation.json").read_text())
    print("Original fixture scientific results identical to Phase 5:",
          all({k: v for k, v in new.items() if k != "timing"} == old
              for new, old in zip(json.loads(json.dumps(archived_cases)), frozen["exact_cases"], strict=True)))
    print("Wrote", args.output)
