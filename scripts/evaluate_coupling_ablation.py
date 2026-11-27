"""Run the synthetic C1 matched-marginal coupling ablation."""

import argparse
import json
from pathlib import Path

from polaris.coupling_ablation import coupling_report
from polaris.data import ROOT, config, write_json

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation/phase4")
    args = parser.parse_args()
    report = coupling_report(config("coupling_ablation"))
    args.output.mkdir(parents=True, exist_ok=True)
    write_json(args.output / "coupling_ablation.json", report)
    print(json.dumps(report["paired_summary"], indent=2))
