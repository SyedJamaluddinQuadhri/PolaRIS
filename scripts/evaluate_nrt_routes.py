import argparse
from pathlib import Path

from polaris.retrospective_routes import score_routes

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Replay held-out route choices on issue-gated SIC vintages.")
    parser.add_argument("--archive", type=Path, default=Path("data/archive"))
    args = parser.parse_args()
    print(score_routes(args.archive)["summary"])
