"""Reproduce the Phase 5 synthetic ablation and bounded exact routing checks."""

import argparse
import json
from pathlib import Path

from polaris.data import ROOT, config, sha256, write_json
from polaris.evidence_ablation import evidence_report
from polaris.routing_validation import routing_report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation/phase5")
    args = parser.parse_args()
    settings = config("evidence_routing")
    inputs = {
        name: sha256(ROOT / "configs" / f"{name}.json")
        for name in ("evidence_routing", "evidence", "objectives", "vessels", "region", "evaluation")
    }
    fixture = ROOT / "data" / "demo_validation_blocks.npz"
    modules = ("decision", "evaluate", "evidence_ablation", "hazard", "quality", "routing",
               "routing_validation", "scenarios")
    provenance = {
        "configuration_version": settings["version"], "config_sha256": inputs,
        "synthetic_blocks": sha256(fixture) if fixture.exists() else "generated-by-reserve_fixture",
        "module_sha256": {name: sha256(ROOT / "polaris" / f"{name}.py") for name in modules},
    }
    routing = routing_report(settings["exact_fixtures"])
    evidence = evidence_report(settings["synthetic"])
    args.output.mkdir(parents=True, exist_ok=True)
    write_json(args.output / "routing_validation.json", {**provenance, **routing})
    write_json(args.output / "evidence_ablation.json", {**provenance, **evidence})
    print(json.dumps({"evidence": evidence["policy_summary"], "routing": routing["summary"]}, indent=2))
