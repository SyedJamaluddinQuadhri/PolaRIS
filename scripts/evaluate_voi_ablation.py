"""Reproduce the Phase 6 synthetic navigation VOI audit and ablations."""

import argparse
import json
from pathlib import Path

from polaris.data import ROOT, config, sha256, write_json
from polaris.voi_ablation import voi_report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation/phase6")
    args = parser.parse_args()
    settings = config("voi_ablation")
    report, runtime = voi_report(settings, config("evaluation")["synthetic"])
    modules = ("evaluate", "scenarios", "hazard", "quality", "routing", "routing_validation", "voi", "voi_ablation")
    configs = ("voi_ablation", "evaluation", "evidence", "vessels", "objectives", "region")
    provenance = {
        "configuration_version": settings["version"],
        "config_sha256": {key: sha256(ROOT / "configs" / f"{key}.json") for key in configs},
        "module_sha256": {key: sha256(ROOT / "polaris" / f"{key}.py") for key in modules},
    }
    blocks = ROOT / "data" / "demo_validation_blocks.npz"
    provenance["synthetic_blocks"] = sha256(blocks) if blocks.exists() else "generated-by-reserve_fixture"
    args.output.mkdir(parents=True, exist_ok=True)
    write_json(args.output / "voi_ablation.json", {**provenance, **report})
    write_json(args.output / "voi_runtime.json", {
        "configuration_version": settings["version"], "units": "milliseconds",
        "scope": "One run. Includes route and loss setup, shared fit, and evaluation loop with metric aggregation.",
        **runtime,
    })
    print(json.dumps({
        label: row["cost_sweep"]["1"]["policies"]["decision_aware"]["mean_net_regret_reduction"]
        for label, row in report["route_controls"].items()
    }, indent=2))
