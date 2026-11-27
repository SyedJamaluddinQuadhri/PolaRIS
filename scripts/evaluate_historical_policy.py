"""Run the frozen historical SIC evidence-policy comparison offline."""

import argparse
from pathlib import Path

from polaris.data import ROOT, write_json
from polaris.historical_policy import historical_policy_report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation/scientific_validation/c2_sic.json")
    args = parser.parse_args()
    report = historical_policy_report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, report)
    print(report["overall"])
