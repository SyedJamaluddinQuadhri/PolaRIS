"""Exploratory alternate vessel replay on the same frozen environmental worlds."""

import argparse
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from polaris.data import write_json
from polaris.hazard import VESSELS, field
from polaris.routing import RouteGraph, cvar
from polaris.sequential import voyage
from scripts.evaluate_integrated import CFG, NAV, OUT, audit, paired, represent
from scripts.evaluate_observation_acquisition import OUT as VOI_OUT
from scripts.evaluate_observation_acquisition import Acquisition, service_factory
from scripts.evaluate_sequential import world


def sensitivity(output):
    rows = []
    thresholds = json.loads((VOI_OUT / "development.json").read_text())["thresholds"]
    for i, (family, scenario) in enumerate(CFG["families"].items()):
        for j in range(CFG["per_family"]):
            seed = [CFG["heldout_seed"], i, j]
            truth, releases = world(scenario, np.random.SeedSequence(seed))

            def swap(graph):
                return RouteGraph(field(graph.grid.scenario, VESSELS["ice-capable"]))

            truth = swap(truth)
            releases = [replace(r, graph=swap(r.graph)) if r.graph else r for r in releases]
            row = {"family": family, "seed": seed}
            for system in ("S0", "S5"):
                active = system == "S5"
                graphs = releases if active else represent(releases, "mean", [], False)
                obs = (
                    Acquisition("V5", family, service_factory(truth, seed, family), thresholds, [])
                    if active
                    else None
                )
                trip = voyage(
                    "R1" if active else "R0",
                    graphs,
                    truth,
                    NAV,
                    0.035,
                    {},
                    observation=obs,
                    strict_periodic=active,
                )
                audit(trip, releases)
                row[system] = dict(
                    total=trip["loss"]
                    + 0.002 * trip["distance_km"]
                    + 0.01 * trip["elapsed_hours"]
                    + (obs.record.get("cost", 0) if obs else 0),
                    completed=trip["completed"],
                )
            rows.append(row)
    write_json(
        output,
        dict(
            category=CFG["category"],
            design="Exploratory matched ice-capable vessel; same 60 worlds.",
            episodes=rows,
            paired=paired([r["S0"]["total"] - r["S5"]["total"] for r in rows], CFG["per_family"]),
            cvar90={s: cvar(np.array([r[s]["total"] for r in rows]), 0.9) for s in ("S0", "S5")},
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT / "vessel_sensitivity.json")
    sensitivity(parser.parse_args().output)
