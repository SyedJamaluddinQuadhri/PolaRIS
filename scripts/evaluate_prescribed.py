import argparse
from pathlib import Path

from polaris.historical_drift import run

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate exact scatterometer targets with prescribed reanalysis.")
    parser.add_argument("--archive", type=Path, default=Path("data/archive"))
    parser.add_argument("--tracks", type=Path, default=Path("data/raw/byu-icebergs-v8.zip"))
    args = parser.parse_args()
    report = run(args.archive, args.tracks)
    for lead, record in report["matched_iceberg_by_lead_hours"].items():
        print(lead, record["n"], {name: result["fde_km"] for name, result in record["models"].items()})
