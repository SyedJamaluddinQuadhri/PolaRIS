import argparse
from pathlib import Path

from polaris.data import build_archive
from polaris.evaluate import historical_report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the retrospective SIC and iceberg archive.")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("data/archive"))
    options = parser.parse_args()
    summary = build_archive(options.raw, options.output)
    historical_report(options.output)
    print(f"Archived {summary['sic_days']} SIC days and {summary['track_rows']} track records.")
