"""Reproduce the registered final-product seasonal SIC experiment."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError

import numpy as np
import torch
import xarray as xr

from polaris.calibration import (
    SIC_REGIME_NAMES,
    interval_diagnostics,
    issue_radius,
    regime_radii,
    sic_regime,
)
from polaris.data import NSIDC, ROOT, config, fetch, sha256, sic_arrays, write_json
from polaris.seaice_ml import HORIZONS, TemporalCNN, cases
from scripts.prepare_verification_sic import PACK, quality_screen
from scripts.verify_historical_forecasts import point

OUT = ROOT / "data/evaluation/scientific_validation/multiseason"
CFG = config("multiseason_sic")
MODEL = ROOT / "data/archive/sic_temporal_cnn.pt"


def read(path):
    return json.loads(path.read_text())


def windows(settings=CFG):
    blocks = [date.fromisoformat(v) for group in ("calibration", "evaluation") for v in settings[group]]
    if blocks[0] - timedelta(days=2) <= date(2023, 10, 15) or any(
        (b - a).days <= 10 for a, b in zip(blocks, blocks[1:])
    ):
        raise ValueError("Overlapping forecast windows or development data")
    return blocks


def acquire(group, settings=CFG, directory=OUT, *, allow_missing=False):
    windows(settings)
    if group == "evaluation" and not (directory / "fit.json").exists():
        raise ValueError("Freeze calibration first")
    directory.mkdir(parents=True, exist_ok=True)
    surface_file = PACK / "surface-mask.nc"
    if sha256(surface_file) != read(PACK / "manifest.json")[surface_file.name]["sha256"]:
        raise ValueError("Changed surface mask")
    with xr.open_dataset(surface_file, engine="h5netcdf", mask_and_scale=False) as ds:
        surface = ds.surface_type.values
        native_x, native_y = ds.x.values, ds.y.values
    with xr.open_dataset(ROOT / "data/archive/feature_cube.nc", engine="h5netcdf") as ds:
        xs, ys = ds.x.values, ds.y.values
    for origin in settings[group]:
        path = directory / (origin + ".npz")
        metadata = path.with_suffix(".json")
        if metadata.exists():
            if sha256(path) != read(metadata)["sha256"]:
                raise ValueError("Changed regional cube")
            continue
        dates = [date.fromisoformat(origin) + timedelta(days=i) for i in range(-2, 9)]
        with TemporaryDirectory() as tmp:

            def download(day):
                sensor = "F17" if day.year <= 2024 else "am2"
                name = f"sic_pss25_{day:%Y%m%d}_{sensor}_v06r00.nc"
                local = Path(tmp) / name
                url = f"{NSIDC}south/daily/{day.year}/{name}"
                try:
                    rec = fetch(url, local, "NSIDC G02202 SIC", "v06r00")
                except HTTPError as error:
                    if error.code != 404 or not allow_missing:
                        raise
                    return day, None, {"url": url, "http_status": error.code}
                return day, local, rec

            with ThreadPoolExecutor(max_workers=4) as pool:
                files = list(pool.map(download, dates))
            grids, records = [], []
            for d, local, r in files:
                if local is None:
                    grids.append(np.full((len(ys), len(xs)), np.nan, dtype=np.float32))
                    records.append(dict(r, date=str(d)))
                    continue
                with xr.open_dataset(local, engine="h5netcdf") as ds:
                    if not np.array_equal(ds.x, native_x) or not np.array_equal(ds.y, native_y):
                        raise ValueError("Native grid and surface mask differ")
                sic, flags, interp, created, idx = sic_arrays(local, xs, ys, d)
                grids.append(quality_screen(sic, surface[idx], flags, interp))
                records.append(dict(r, date=str(d), created=created))
        np.savez_compressed(path, sic=grids, x=xs, y=ys)
        write_json(
            metadata, {"sha256": sha256(path), "records": records, "mask_sha256": sha256(surface_file)}
        )
        print("Retained", origin, flush=True)


def predictions(group, settings=CFG, directory=OUT):
    windows(settings)
    if sha256(MODEL) != "acfd9dfd3ff1ffd3731cb8dae056eeb8b145c99c02f5caab6c9c72d2ea317dd5":
        raise ValueError("CNN checkpoint changed")
    torch.set_num_threads(2)
    model = TemporalCNN()
    model.load_state_dict(torch.load(MODEL, map_location="cpu", weights_only=True))
    model.eval()
    output = {}
    for block in settings[group]:
        path = directory / (block + ".npz")
        if sha256(path) != read(path.with_suffix(".json"))["sha256"]:
            raise ValueError("Regional input checksum mismatch")
        with np.load(path) as data:
            x, y, valid = cases(data["sic"], [2 + offset for offset in settings["origin_day_offsets"]])
        with torch.no_grad():
            cnn = model(x).numpy()
        truth = np.where(valid.numpy(), y.numpy(), np.nan)
        origin = np.where(x[:, 5].numpy().astype(bool), x[:, 2].numpy(), np.nan)
        for i, h in enumerate(HORIZONS):
            for name, pred in (("persistence", origin), ("cnn", cnn[:, i])):
                output[block, h, name] = (origin, pred, truth[:, i])
    return output


def fit(rows):
    origin, pred, truth = (np.concatenate(a) for a in zip(*rows, strict=True))
    errors = truth - pred
    level = CFG["nominal"]
    radius, _ = issue_radius(errors, level)
    if radius is None:
        raise ValueError("No valid calibration observations")
    estimates = regime_radii(origin, errors, level, radius)
    result = {}
    for i, name in enumerate(SIC_REGIME_NAMES):
        err = np.abs(errors[sic_regime(origin) == i])
        valid = err[np.isfinite(err)]
        positive = valid[valid > 0]
        result[name] = {
            "baseline": estimates[name]["radius"],
            "floor": float(np.median(positive)) if positive.size else 0.0,
            "valid": len(valid),
            "zero_fraction": float(np.mean(valid == 0)) if valid.size else None,
            "fallback": estimates[name]["fallback"],
        }
    return result


def score(row, params, policy):
    origin, pred, truth = row
    r = np.array(
        [
            max(p["baseline"], p["floor"] if policy == "floor" else 0.0)
            for p in (params[n] for n in SIC_REGIME_NAMES)
        ]
    )[sic_regime(origin).clip(min=0)]
    lo, hi = np.maximum(0, pred - r), np.minimum(1, pred + r)
    m = interval_diagnostics(truth, lo, hi, CFG["nominal"])
    return {**point(pred, truth), **{k: m[k] for k in ("coverage", "mean_width", "mean_interval_score")}}


def calibrate():
    data = predictions("calibration")
    folds = []
    for held in CFG["calibration"]:
        params = fit([data[b, 72, "persistence"] for b in CFG["calibration"] if b != held])
        folds.append(
            {
                p: score(data[held, 72, "persistence"], params, p)["mean_interval_score"]
                for p in ("baseline", "floor")
            }
        )
    selected = "floor" if sum(f["floor"] - f["baseline"] for f in folds) < 0 else "baseline"
    params = {
        f"{h}_{m}": fit([data[b, h, m] for b in CFG["calibration"]])
        for h in HORIZONS
        for m in ("cnn", "persistence")
    }
    write_json(
        OUT / "fit.json",
        {
            "selected": selected,
            "folds": folds,
            "parameters": params,
            "config_sha256": sha256(ROOT / "configs/multiseason_sic.json"),
            "blocks": CFG["calibration"],
        },
    )
    print("Calibration selected", selected, folds)


def evaluate():
    locked = read(OUT / "fit.json")
    if (
        locked["config_sha256"] != sha256(ROOT / "configs/multiseason_sic.json")
        or locked["blocks"] != CFG["calibration"]
    ):
        raise ValueError("Registration differs from fit")
    rows = []
    for (b, h, m), row in predictions("evaluation").items():
        for p in dict.fromkeys(["baseline", locked["selected"]]):
            rows.append(
                dict(
                    window=b,
                    hours=h,
                    model=m,
                    policy=p,
                    **score(row, locked["parameters"][f"{h}_{m}"], p),
                )
            )
    summary = []
    for h, m, p in sorted({(r["hours"], r["model"], r["policy"]) for r in rows}):
        group = [r for r in rows if (r["hours"], r["model"], r["policy"]) == (h, m, p) and r["n"]]
        summary.append(
            dict(
                hours=h,
                model=m,
                policy=p,
                windows=len(group),
                **{
                    k: float(np.mean([r[k] for r in group])) if group else None
                    for k in ("mae", "rmse", "bias", "coverage", "mean_width", "mean_interval_score")
                },
            )
        )
    write_json(
        OUT / "results.json",
        {
            "category": CFG["category"],
            "fit_sha256": sha256(OUT / "fit.json"),
            "windows": rows,
            "summary": summary,
        },
    )
    print("Scored", len(rows), "paired window/model/policy rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["calibration", "evaluation"])
    parser.add_argument("--acquire", action="store_true")
    args = parser.parse_args()
    if args.acquire:
        acquire(args.stage)
    if args.stage == "calibration":
        calibrate()
    else:
        evaluate()
