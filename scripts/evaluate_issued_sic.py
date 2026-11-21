import argparse
from pathlib import Path

from polaris.issued_sic import run

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Benchmark cutoff-gated NSIDC NRT SIC persistence.")
    parser.add_argument("--raw", type=Path, default=Path("data/raw/nrt"))
    parser.add_argument("--output", type=Path, default=Path("data/archive"))
    args = parser.parse_args()
    report = run(args.raw, args.output)
    print(report["test_input_age_days"], {lead: score["mae"] for lead, score in report["sic_by_lead_hours"].items()})
