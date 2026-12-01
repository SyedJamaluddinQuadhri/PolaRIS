"""Measure cold-process demo scaling at three supported ensemble sizes."""

import argparse
import json
import platform
import resource
import subprocess
import sys
from time import perf_counter

import numpy as np

from polaris.data import config, write_json
from polaris.hazard import VESSELS, field
from polaris.routing import Q, RouteGraph, cvar, route_candidates
from polaris.scenarios import build, fixture
from scripts.evaluate_integrated import OUT


def measure(n):
    times = {}

    def timed(key, fn):
        start = perf_counter()
        value = fn()
        times[key] = perf_counter() - start
        return value

    region = config("region")
    timed("fixture_load_s", fixture)
    scenario = timed("ensemble_s", lambda: build(members=n))
    grid = timed("hazard_s", lambda: field(scenario, VESSELS["research"]))
    timed("evidence_s", lambda: grid.evidence(7, 2, 0))
    graph = RouteGraph(grid)
    routes = timed(
        "route_candidates_s",
        lambda: route_candidates(
            graph, tuple(region["start"]), tuple(region["goal"]), scenario.issue_time
        ),
    )
    timed("whole_route_cvar_s", lambda: [cvar(r.loss, Q) for r in routes])
    return dict(
        members=n,
        grid=list(scenario.land.shape),
        routes=len(routes),
        timings=times,
        peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--members", type=int)
    parser.add_argument("--output", default=OUT / "scaling.json", type=type(OUT))
    args = parser.parse_args()
    if args.members:
        print(json.dumps(measure(args.members)))
    else:
        rows = [
            json.loads(
                subprocess.check_output(
                    [sys.executable, "-m", "scripts.benchmark_integrated", "--members", str(n)]
                )
            )
            for n in (8, 24, 48)
        ]
        write_json(
            args.output,
            dict(host=platform.platform(), python=sys.version, numpy=np.__version__, measurements=rows),
        )
