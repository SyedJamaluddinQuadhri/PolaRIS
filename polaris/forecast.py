"""Masked baseline forecasts and split-fit empirical residual intervals."""

import numpy as np
from pyproj import Proj
from scipy.ndimage import uniform_filter

PROJECTION = Proj("EPSG:3031")


def persistence(latest: np.ndarray, leads_hours: np.ndarray) -> np.ndarray:
    return np.broadcast_to(np.clip(latest, 0, 1), (len(leads_hours), *latest.shape)).copy()


def constant_velocity(positions_m: np.ndarray, elapsed_hours: np.ndarray, leads_hours: np.ndarray,
                      max_gap_hours: float = 96) -> np.ndarray:
    positions = np.asarray(positions_m, dtype=float)
    hours = np.asarray(elapsed_hours, dtype=float)
    if len(hours) < 2 or positions.shape != (len(hours), 2) or not np.all(np.isfinite(positions)):
        raise ValueError("Constant velocity requires at least two positioned observations.")
    if not np.all(np.isfinite(hours)) or (np.diff(hours) <= 0).any():
        raise ValueError("Track observation times must be strictly increasing.")
    gap = hours[-1] - hours[-2]
    if gap > max_gap_hours:
        raise ValueError("Track gap exceeds supported velocity estimation window.")
    velocity = (positions[-1] - positions[-2]) / gap
    return positions[-1] + np.asarray(leads_hours)[:, None] * velocity


def rotate_to_grid(east_north: np.ndarray, longitude: float, latitude: float) -> np.ndarray:
    factors = PROJECTION.get_factors(longitude, latitude)
    angle = np.deg2rad(factors.meridian_convergence)
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    return np.asarray(east_north) @ rotation.T * factors.meridional_scale


def physics_drift(initial_m: np.ndarray, leads_hours: np.ndarray, wind_xy: np.ndarray,
                  current_xy: np.ndarray, windage: float = .02) -> np.ndarray:
    """Integrate time-varying grid velocity in projected m/s with trapezoidal steps."""
    times = np.asarray(leads_hours, dtype=float)
    velocity = np.asarray(current_xy) + windage * np.asarray(wind_xy)
    if (not len(times) or times[0] != 0 or (np.diff(times) <= 0).any()
            or velocity.shape != (len(times), 2) or not np.isfinite(velocity).all() or windage < 0):
        raise ValueError("Drift needs ordered leads from zero and finite aligned grid vectors.")
    step = np.diff(times)[:, None] * 3600
    offsets = np.cumsum((velocity[:-1] + velocity[1:]) * .5 * step, axis=0)
    return np.asarray(initial_m) + np.vstack([np.zeros((1, 2)), offsets])


def empirical_radius(residuals: np.ndarray, coverage: float) -> float:
    """Fit an empirical absolute-error quantile on a separate calibration block."""
    if not 0 < coverage < 1:
        raise ValueError("Coverage must be between zero and one.")
    errors = np.abs(np.asarray(residuals))
    errors = errors[np.isfinite(errors)]
    if not errors.size:
        raise ValueError("No finite calibration residuals.")
    return float(np.quantile(errors, coverage, method="higher"))


def interval_metrics(actual: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> dict:
    actual, lower, upper = np.broadcast_arrays(actual, lower, upper)
    keep = np.isfinite(actual) & np.isfinite(lower) & np.isfinite(upper)
    if not keep.any():
        return {"n": 0, "coverage": None, "mean_width": None}
    if (lower[keep] > upper[keep]).any():
        raise ValueError("Inverted interval.")
    return {"n": int(keep.sum()),
            "coverage": float(((actual[keep] >= lower[keep]) & (actual[keep] <= upper[keep])).mean()),
            "mean_width": float((upper[keep] - lower[keep]).mean())}


def calibration_metrics(actual: np.ndarray, lower: np.ndarray, upper: np.ndarray, nominal: float) -> dict:
    metrics = interval_metrics(actual, lower, upper)
    coverage = metrics["coverage"]
    return {**metrics, "nominal_coverage": nominal,
            "absolute_coverage_error": abs(coverage - nominal) if coverage is not None else None}

def masked_ssim(actual: np.ndarray, predicted: np.ndarray, window: int = 7) -> dict:
    """Local structural similarity on windows whose pixels are all valid."""
    keep = np.isfinite(actual) & np.isfinite(predicted)
    shape = (1,) * (actual.ndim - 2) + (window, window)
    full = uniform_filter(keep.astype(float), size=shape, mode="constant") > 1 - 1e-10
    if not np.any(full):
        return {"windows": 0, "mean": None}
    a, b = np.nan_to_num(actual), np.nan_to_num(predicted)
    ma, mb = [uniform_filter(value, size=shape, mode="constant") for value in (a, b)]
    va, vb, cross = [
        uniform_filter(value, size=shape, mode="constant")
        for value in (np.square(a), np.square(b), a * b)
    ]
    va, vb, cross = np.maximum(0, va - ma**2), np.maximum(0, vb - mb**2), cross - ma * mb
    numerator = (2 * ma * mb + .01**2) * (2 * cross + .03**2)
    denominator = (ma**2 + mb**2 + .01**2) * (va + vb + .03**2)
    return {"windows": int(full.sum()), "mean": float((numerator / denominator)[full].mean())}
