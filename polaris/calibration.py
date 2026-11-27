"""Empirical interval calibration with whole forecast issues as blocks."""

import numpy as np

from polaris.forecast import calibration_metrics, empirical_radius

SIC_REGIME_NAMES = ("open", "mixed", "compact")
SIC_REGIME_BOUNDS = (.15, .80)
MIN_REGIME_CELLS = 5
MIN_REGIME_ISSUES = 3


def sic_regime(prediction: np.ndarray) -> np.ndarray:
    """Classify by issue-time SIC. Missing and invalid SIC has no regime."""
    valid = np.isfinite(prediction) & (prediction >= 0) & (prediction <= 1)
    return np.where(valid, np.searchsorted(SIC_REGIME_BOUNDS, prediction, side="right"), -1)


def issue_radius(residuals: np.ndarray, nominal: float, *, min_cells: int = 1) -> tuple[float | None, int]:
    """Take the empirical nominal quantile of per-issue nominal absolute-error quantiles."""
    if residuals.ndim < 2 or min_cells < 1 or not 0 < nominal < 1:
        raise ValueError("Issue calibration needs an issue axis, valid cell minimum and nominal level.")
    radii = [empirical_radius(issue, nominal) for issue in residuals if np.isfinite(issue).sum() >= min_cells]
    return (empirical_radius(np.asarray(radii), nominal) if radii else None), len(radii)


def regime_radii(prediction: np.ndarray, residuals: np.ndarray, nominal: float,
                 fallback: float) -> dict[str, dict]:
    if prediction.shape != residuals.shape:
        raise ValueError("Calibration predictions and residuals must have identical shapes.")
    regimes = sic_regime(prediction)
    result = {}
    for code, name in enumerate(SIC_REGIME_NAMES):
        errors = np.where(regimes == code, residuals, np.nan)
        radius, count = issue_radius(errors, nominal, min_cells=MIN_REGIME_CELLS)
        used_fallback = radius is None or count < MIN_REGIME_ISSUES
        result[name] = {"radius": fallback if used_fallback else radius, "issue_count": count,
                        "finite_residual_cells": int(np.isfinite(errors).sum()), "fallback": used_fallback}
    return result


def interval_diagnostics(actual: np.ndarray, lower: np.ndarray, upper: np.ndarray, nominal: float) -> dict:
    """Score the same valid population for coverage, sharpness and proper interval score."""
    if not 0 < nominal < 1:
        raise ValueError("Interval scoring needs a nominal level between zero and one.")
    actual, lower, upper = np.broadcast_arrays(actual, lower, upper)
    summary = calibration_metrics(actual, lower, upper, nominal)
    valid = np.isfinite(actual) & np.isfinite(lower) & np.isfinite(upper)
    width = upper[valid] - lower[valid]
    under = np.maximum(lower[valid] - actual[valid], 0.)
    over = np.maximum(actual[valid] - upper[valid], 0.)
    issue_coverage = [
        float(((a[mask] >= lo[mask]) & (a[mask] <= hi[mask])).mean())
        for a, lo, hi, mask in zip(actual, lower, upper, valid, strict=True) if mask.any()
    ]
    return {
        **summary,
        "issue_count": len(issue_coverage),
        "mean_issue_coverage": float(np.mean(issue_coverage)) if issue_coverage else None,
        "issue_fraction_meeting_nominal": float((np.asarray(issue_coverage) >= nominal).mean())
        if issue_coverage else None,
        "median_width": float(np.median(width)) if width.size else None,
        "mean_interval_score": float(np.mean(width + (2 / (1 - nominal)) * (under + over))) if width.size else None,
        "below_interval_fraction": float((under > 0).mean()) if width.size else None,
        "above_interval_fraction": float((over > 0).mean()) if width.size else None,
    }
