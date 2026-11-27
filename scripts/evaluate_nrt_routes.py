"""Compare the archived UTC schedule with the training-release-aligned schedule."""

import argparse
import json
from pathlib import Path

from polaris.retrospective_routes import score_routes

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Replay held-out route choices on issue-gated SIC vintages.")
    parser.add_argument("--archive", type=Path, default=Path("data/archive"))
    parser.add_argument("--output", type=Path, default=Path("data/evaluation/phase2"))
    args = parser.parse_args()
    if args.output.resolve() == args.archive.resolve():
        parser.error("Use an output directory separate from the input archive.")
    results = {}
    for schedule, release_aligned in (("archived-midnight", False), ("training-release-aligned", True)):
        report = score_routes(args.archive, args.output / schedule, release_aligned=release_aligned)
        results[schedule] = {"issue_schedule": report["issue_schedule"], **report["diagnostics"]}
    print(json.dumps(results, indent=2))
