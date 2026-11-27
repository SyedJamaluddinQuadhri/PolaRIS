"""Reproduce the frozen SIC baseline and the as-of calibration comparisons offline."""

import argparse
from pathlib import Path

from polaris.data import ROOT, write_json
from polaris.forecast_calibration import LEVELS, forecast_calibration_report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation/phase3")
    args = parser.parse_args()
    report = forecast_calibration_report(ROOT / "data/archive", ROOT / "data/evaluation/v2")
    args.output.mkdir(parents=True, exist_ok=True)
    write_json(args.output / "forecast_calibration.json", report)
    for lead, result in report["sic"]["by_lead_hours"].items():
        print(f"{lead} h, {result['as_of_calibration_issue_count']} as-of calibration issues")
        for nominal in LEVELS:
            print(f"  Nominal {nominal:.0%}")
            for method, item in result["levels"][str(int(100 * nominal))].items():
                m = item["overall"]
                print(f"    {method}: coverage {m['coverage']:.1%}, mean width {m['mean_width']:.1%}, "
                      f"interval score {m['mean_interval_score']:.3f}")
