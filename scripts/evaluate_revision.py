"""Recompute the archived and controlled benchmarks in a versioned output directory."""

import argparse
import importlib.util
import json
import platform
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from polaris import historical_drift, issued_sic
from polaris.data import ROOT, Mode, config, sha256, write_json
from polaris.evaluate import historical_report, synthetic_report
from polaris.retrospective_routes import DATASET_ID, score_routes
from polaris.route_benchmarks import route_benchmarks
from polaris.voi import decision_control

ARCHIVE = ROOT / "data" / "archive"


def revision() -> str:
    run = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        raise ValueError("Provide --code-version when evaluating an exported source bundle.")
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--", "polaris", "scripts", "configs", "pyproject.toml"],
        cwd=ROOT, text=True,
    )
    return run.stdout.strip() + ("+working-tree" if status.strip() else "")


def run(output: Path, code_version: str) -> dict:
    if output.resolve() in (ARCHIVE.resolve(), ARCHIVE.parent.resolve()):
        raise ValueError("Use a distinct output directory to preserve the archived baselines.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".polaris-evaluation-", dir=output.parent) as temporary:
        staged = Path(temporary)
        manifest = build_reports(staged, code_version)
        output.mkdir(exist_ok=True)
        for filename in (*manifest["artifacts"], "manifest.json"):
            (staged / filename).replace(output / filename)
    return manifest


def build_reports(output: Path, code_version: str) -> dict:
    settings = config("evaluation")
    config_names = ("evaluation", "objectives", "evidence", "region", "vessels")
    configurations = {name: config(name) for name in config_names}
    split_file = ARCHIVE / "split_manifest.json"
    splits = json.loads(split_file.read_text())
    elapsed = {}

    def record(name: str, compute, inputs: tuple[Path, ...], **provenance):
        start = perf_counter()
        result = compute()
        elapsed[name] = round(perf_counter() - start, 3)
        result.update(provenance)
        result["run"] = {
            "version": settings["version"], "code_version": code_version,
            "elapsed_seconds": elapsed[name],
            "input_digests": {path.name: sha256(path) for path in inputs},
        }
        write_json(output / f"{name}.json", result)
        return result

    sic_cube = ARCHIVE / "feature_cube.nc"
    fixture = ROOT / "data" / "demo_validation_blocks.npz"
    archive_provenance = {
        "dataset_id": "nsidc-g02202-v6-and-byu-v8-archival-2023",
        "model_version": "0.2.0",
        "evaluation_period": [splits["test"]["start"], splits["test"]["target_end"]],
    }
    record("baseline_metrics", lambda: historical_report(ARCHIVE, output),
           (sic_cube, split_file, ARCHIVE / "iceberg_tracks.csv"), **archive_provenance)
    if importlib.util.find_spec("torch") is not None:
        from polaris.seaice_ml import replay_cached

        record("sic_temporal_cnn_metrics", lambda: replay_cached(ARCHIVE),
               (sic_cube, split_file, ARCHIVE / "sic_temporal_cnn.pt"), **archive_provenance)
    record("prescribed_iceberg_metrics", lambda: historical_drift.replay_cached(ARCHIVE, output),
           (split_file, ARCHIVE / "scatterometer_tracks.csv", ARCHIVE / "prescribed_forcing.nc"),
           dataset_id="byu-v8-original-observations-era5-glorys-prescribed-2023",
           model_version="0.2.0", validation_split="validation", evaluation_split="test",
           evaluation_period=archive_provenance["evaluation_period"])
    nrt = (ARCHIVE / "nrt_sic_cube.nc", ARCHIVE / "nrt_source_manifest.json")
    issued = record("nrt_sic_metrics", lambda: issued_sic.replay_cached(ARCHIVE, output), nrt,
                    dataset_id=DATASET_ID, model_version="0.2.0")
    retained_index = ARCHIVE / issued["replay_index"]["name"]
    if issued["replay_index"]["sha256"] != sha256(retained_index):
        raise ValueError("Reconstructed issue-time index differs from the archived route inputs.")
    record("nrt_route_metrics", lambda: score_routes(ARCHIVE, output), (*nrt, retained_index))
    record("synthetic_metrics", lambda: synthetic_report(output, settings["synthetic"]), (fixture,))
    record("route_benchmarks", lambda: route_benchmarks(settings), (fixture,))
    record("voi_control", lambda: decision_control(settings["voi_control"]), (), mode=Mode.SYNTHETIC.value,
           dataset_id="polaris-two-action-voi-control-v2", model_version="0.2.0",
           fit_and_test=settings["voi_control"])
    manifest = {
        "version": settings["version"], "code_version": code_version, "python": platform.python_version(),
        "configuration": configurations,
        "config_digests": {name: sha256(ROOT / "configs" / f"{name}.json") for name in config_names},
        "archival_splits": splits, "duration_seconds_by_experiment": elapsed,
        "artifacts": {file.name: sha256(file) for file in sorted(output.iterdir())
                      if file.is_file() and file.name != "manifest.json"},
        "limitations": [
            "The temporal CNN is re-scored from its frozen checkpoint when CPU PyTorch is installed.",
            "Aged retained SIC vintages cannot establish joint issue-time navigation performance.",
            "No exact issue-time matched iceberg targets are available from the audited 24–72 h archive sample.",
        ],
    }
    write_json(output / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "evaluation" / config("evaluation")["version"])
    parser.add_argument("--code-version", help="Source revision when Git metadata is unavailable.")
    args = parser.parse_args()
    result = run(args.output, args.code_version or revision())
    print(json.dumps(result["duration_seconds_by_experiment"], indent=2))
