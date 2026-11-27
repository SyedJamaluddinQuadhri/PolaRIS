"""Build the scientific validation eligibility census from local evidence only."""

import argparse
from pathlib import Path

from polaris.data import ROOT, sha256, write_json
from polaris.historical_drift import LEADS as DRIFT_LEADS
from polaris.historical_eligibility import issue_census, prescribed_overlap
from polaris.issued_sic import LEADS as SIC_LEADS


def run(archive: Path, routes: Path, out: Path) -> None:
    table, facts = issue_census(archive, routes)
    test = table[table.split == "test"]
    out.mkdir(parents=True, exist_ok=True)
    path = out / "historical_issues.csv"
    table.to_csv(path, index=False)
    by_clock = {}
    for hour, group in test.groupby(test.issue_utc.str.slice(11, 13)):
        decisions = group.filter(regex=r"_(fast|safer)$")
        by_clock[hour] = {
            "issues": len(group), "distinct_sic_inputs": group.sic_input_sha256.nunique(),
            "verified_decisions": int(decisions.eq("planned_and_verified_sic").sum().sum()),
            "issues_with_verified_route": int(decisions.eq("planned_and_verified_sic").any(axis=1).sum()),
            "future_berg_date_only_issue_counts": {
                h: int(group[f"usnic_future_ids_{h}h"].ne("").sum()) for h in DRIFT_LEADS},
            "exact_valid_time_object_metadata": {
                p: {h: group[f"{p}_{h}h"].value_counts().to_dict() for h in DRIFT_LEADS}
                for p in ("GFS", "RTOFS")},
        }
    # The date-only archive can prove impossibility. A nonzero upper bound
    # cannot establish how many cases would pass the timed joint checks.
    upper_bound = int(test.dated_pair_ids_any_lead.ne("").sum())
    facts.update({
        "protocol": "historical-eligibility-v1", "issue_table_sha256": sha256(path),
        "archive_checksums": {p.name: sha256(p) for p in sorted(archive.iterdir()) if p.suffix in {".nc", ".csv", ".json"}
                              and (p.name.startswith(("nrt_", "prescribed", "operational_", "scatterometer", "iceberg_tracks"))
                                   or p.name in ("feature_cube.nc", "source_manifest.json", "split_manifest.json"))},
        "test_schedules": by_clock,
        "issue_upper_bound_from_same_berg_date_pairs_alone": upper_bound,
        "eligible_joint_issues": 0 if upper_bound == 0 else None,
        "midnight_sic_forecast_counts": {
            split: {h: int(group[f"target_{h}h_common_cells"].gt(0).sum()) for h in SIC_LEADS}
            for split, group in table[table.issue_utc.str.slice(11, 13) == "00"].groupby("split")},
        "as_of_eligible_training_labels": {h: int(table[f"training_{h}h_fit_eligible"].sum()) for h in SIC_LEADS},
        "as_of_eligible_calibration_labels": {h: int(table[f"calibration_{h}h_fit_eligible"].sum()) for h in SIC_LEADS},
        "prescribed_2023": prescribed_overlap(archive),
    })
    write_json(out / "eligibility_summary.json", facts)
    print(f"{len(table)} issue rows, {len(test)} held-out issue clocks, "
          f"{facts['eligible_joint_issues']} issue-time joint cases")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / "data/archive")
    parser.add_argument("--routes", type=Path, default=ROOT / "data/evaluation/phase2")
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation/scientific_validation")
    args = parser.parse_args()
    run(args.archive, args.routes, args.output)
