"""Measure descriptive historical SIC and prescribed drift contrasts without refitting."""

import argparse
from pathlib import Path

from polaris.data import ROOT, write_json
from polaris.historical_contrasts import forecast_contrasts

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation/scientific_validation/forecast_contrasts.json")
    args = parser.parse_args()
    report = forecast_contrasts()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, report)
    print(report["sic"]["by_lead_hours"][72]["levels"]["80"]["difference_vs_as_of_pool"])
    print(report["iceberg"]["by_lead_hours"][48]["difference_vs_velocity_km"]["wind_current"])
