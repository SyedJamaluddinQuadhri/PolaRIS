"""Controlled synthetic C1 replication across two forecast draws on shared truths."""
import argparse

from polaris.coupling_ablation import coupling_report
from polaris.data import ROOT, config, write_json

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subset", action="store_true")
    name = "coupling_subset_replication" if parser.parse_args().subset else "coupling_replication"
    protocol = config(name)
    out = ROOT / "data/evaluation/scientific_validation" / name
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for seed in protocol["forecast_seeds"]:
        settings = dict(config(protocol["base"]), forecast_seed=seed)
        if "member_count" in protocol:
            settings["member_count"] = protocol["member_count"]
        report = coupling_report(settings)
        report["category"] = protocol["category"]
        write_json(out / f"seed_{seed}.json", report)
        summary[seed] = report["paired_summary"]
        print(seed, summary[seed], flush=True)
    write_json(out / "summary.json", {"protocol": protocol, "paired_results": summary})
