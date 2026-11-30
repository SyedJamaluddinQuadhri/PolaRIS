"""Fit asymmetric SIC intervals and verify them on the registered second holdout."""

import argparse

import numpy as np

from polaris.calibration import SIC_REGIME_NAMES, interval_diagnostics, sic_regime
from polaris.data import ROOT, config, sha256, write_json
from scripts.multiseason_sic import MODEL, OUT, acquire, fit, point, predictions, read

SETTINGS = config("multiseason_sic_extension")
REGISTRATION = ROOT / "configs/multiseason_sic_extension.json"
DEST = OUT.parent / "multiseason_extension"
METHODS = ("baseline", "asymmetric")
METRICS = ("mae", "rmse", "coverage", "mean_width", "mean_interval_score", "zero_width_fraction")


def weighted_quantiles(blocks):
    if not blocks:
        raise ValueError("Quantiles require at least one supported window")
    values = np.concatenate(blocks)
    weights = np.concatenate([np.full(len(block), 1 / len(block)) for block in blocks])
    order = np.argsort(values, kind="stable")
    cdf = weights[order].cumsum() / weights.sum()
    return values[order][np.searchsorted(cdf, [0.1, 0.9])].tolist()


def parameters(rows):
    baseline = fit(rows)
    errors = [truth - predicted for _, predicted, truth in rows]
    pooled = weighted_quantiles([e[np.isfinite(e)] for e in errors if np.isfinite(e).any()])
    regimes = [sic_regime(origin) for origin, _, _ in rows]
    for code, name in enumerate(SIC_REGIME_NAMES):
        blocks = [
            e[(regime == code) & np.isfinite(e)] for e, regime in zip(errors, regimes, strict=True)
        ]
        supported = [block for block in blocks if len(block) >= 5]
        baseline[name]["offsets"] = weighted_quantiles(supported) if len(supported) >= 3 else pooled
        baseline[name]["asymmetric_support_windows"] = len(supported)
    return baseline


def score(row, fitted, method):
    origin, predicted, truth = row
    regime = sic_regime(origin)
    if method == "asymmetric":
        offsets = [fitted[name]["offsets"] for name in SIC_REGIME_NAMES]
    else:
        offsets = [[-fitted[name]["baseline"], fitted[name]["baseline"]] for name in SIC_REGIME_NAMES]
    bounds = np.clip(predicted[..., None] + np.asarray(offsets)[regime.clip(min=0)], 0, 1)
    lower, upper = bounds[..., 0], bounds[..., 1]
    result = {}
    groups = [("all", regime >= 0), *((name, regime == i) for i, name in enumerate(SIC_REGIME_NAMES))]
    for name, mask in groups:
        valid = mask & np.isfinite(truth) & np.isfinite(predicted)
        y = np.where(valid, truth, np.nan)
        interval = interval_diagnostics(y, lower, upper, SETTINGS["nominal"])
        result[name] = {
            **point(np.where(valid, predicted, np.nan), y),
            **{key: interval[key] for key in ("coverage", "mean_width", "mean_interval_score")},
            "zero_width_fraction": float(np.mean(upper[valid] == lower[valid])) if valid.any() else None,
        }
    return result


def provenance(directory, group):
    blocks = SETTINGS[group]
    for block in blocks:
        from datetime import date, timedelta

        manifest = read(directory / f"{block}.json")
        expected = [str(date.fromisoformat(block) + timedelta(days=i)) for i in range(-2, 9)]
        if [entry["date"] for entry in manifest["records"]] != expected:
            raise ValueError(f"Incorrect daily vintages for {block}")
    return {block: sha256(directory / f"{block}.json") for block in blocks}


def calibrate():
    calibration = provenance(OUT, "calibration")
    data = predictions("calibration", SETTINGS, OUT)
    folds = []
    fitted = {}
    for h in SETTINGS["leads_hours"]:
        for model in ("persistence", "cnn"):
            rows = {b: data[b, h, model] for b in SETTINGS["calibration"]}
            fitted[f"{h}_{model}"] = parameters(list(rows.values()))
            if model == "persistence":
                for held, row in rows.items():
                    params = parameters([v for b, v in rows.items() if b != held])
                    folds.append(
                        dict(
                            window=held,
                            hours=h,
                            **{m: score(row, params, m)["all"]["mean_interval_score"] for m in METHODS},
                        )
                    )
    selected = "asymmetric" if sum(r["asymmetric"] - r["baseline"] for r in folds) < 0 else "baseline"
    DEST.mkdir(parents=True, exist_ok=True)
    write_json(
        DEST / "fit.json",
        dict(
            selected=selected,
            folds=folds,
            parameters=fitted,
            calibration=calibration,
            configuration=sha256(REGISTRATION),
            checkpoint=sha256(MODEL),
        ),
    )
    print("Selected", selected)


def evaluate():
    fit_path = DEST / "fit.json"
    locked = read(fit_path)
    if (
        locked["configuration"] != sha256(REGISTRATION)
        or locked["checkpoint"] != sha256(MODEL)
        or locked["calibration"] != provenance(OUT, "calibration")
    ):
        raise ValueError("Calibration inputs changed")
    sources = provenance(DEST, "evaluation")
    rows = []
    summary = []
    data = predictions("evaluation", SETTINGS, DEST)
    for h in SETTINGS["leads_hours"]:
        for model in ("persistence", "cnn"):
            for block in SETTINGS["evaluation"]:
                scores = {
                    m: score(data[block, h, model], locked["parameters"][f"{h}_{model}"], m)
                    for m in METHODS
                }
                for regime in scores["baseline"]:
                    pair = {m: scores[m][regime] for m in METHODS}
                    rows.append(dict(hours=h, model=model, window=block, regime=regime, **pair))
            for regime in ("all", *SIC_REGIME_NAMES):
                group = [
                    r
                    for r in rows
                    if r["hours"] == h
                    and r["model"] == model
                    and r["regime"] == regime
                    and r["baseline"]["n"]
                ]
                averages = {
                    m: {
                        key: float(np.mean([r[m][key] for r in group])) if group else None
                        for key in METRICS
                    }
                    for m in METHODS
                }
                differences = [
                    r["asymmetric"]["mean_interval_score"] - r["baseline"]["mean_interval_score"]
                    for r in group
                ]
                summary.append(
                    dict(
                        hours=h,
                        model=model,
                        regime=regime,
                        windows=len(group),
                        interval_score_difference_range=[min(differences), max(differences)]
                        if differences
                        else None,
                        **averages,
                    )
                )
    write_json(
        DEST / "results.json",
        dict(
            category=SETTINGS["category"],
            selected=locked["selected"],
            sources=sources,
            fit_sha256=sha256(fit_path),
            rows=rows,
            summary=summary,
        ),
    )
    print("Scored", len(rows), "paired window and regime comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("calibration", "evaluation"))
    parser.add_argument("--acquire", action="store_true")
    args = parser.parse_args()
    if args.stage == "calibration":
        calibrate()
    else:
        if args.acquire:
            acquire("evaluation", SETTINGS, DEST, allow_missing=True)
        evaluate()
