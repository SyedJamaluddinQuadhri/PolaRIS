"""Joint member construction for the frozen demonstration and ablations."""

import hashlib
from dataclasses import dataclass, replace
from dataclasses import field as default_field
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Literal

import numpy as np

from polaris.data import ROOT, Mode, config
from polaris.forecast import constant_velocity, persistence, physics_drift

Case = Literal["initial", "update", "withheld", "stale"]
Pairing = Literal["deterministic", "independent", "coupled"]
ScenarioEvent = Literal[
    "initial_snapshot", "iceberg_position_correction", "sic_observations_withheld", "iceberg_observation_aged"
]
EVENTS: dict[Case, ScenarioEvent] = {
    "initial": "initial_snapshot",
    "update": "iceberg_position_correction",
    "withheld": "sic_observations_withheld",
    "stale": "iceberg_observation_aged",
}
ISSUE = datetime(2024, 9, 15, 12, tzinfo=UTC)
ORIGIN_CASES = {
    "initial": ISSUE,
    "update": ISSUE + timedelta(hours=2),
    "withheld": ISSUE,
    "stale": ISSUE,
}
REGION = config("region")
FIT_BLOCK_SPAN = tuple(config("evaluation")["synthetic"]["fit_block_span"])
STEP_KM = REGION["step_m"] / 1000
LEADS = np.arange(0, REGION["route_lead_hours"] + 1, REGION["step_hours"])
ROWS, COLS = REGION["demo_shape"]
Y, X = np.indices((ROWS, COLS))
X_M = REGION["demo_origin_m"][0] + STEP_KM * 1000 * np.arange(COLS)
Y_M = REGION["demo_origin_m"][1] + STEP_KM * 1000 * np.arange(ROWS)


@dataclass(frozen=True)
class ScenarioSet:
    id: str
    issue_time: datetime
    case: Case
    method: Pairing
    member_ids: tuple[str, ...]
    sic: np.ndarray
    iceberg_m: np.ndarray
    wind_m_s: np.ndarray
    current_m_s: np.ndarray
    observed_sic: np.ndarray
    land: np.ndarray
    restricted: np.ndarray
    missing: np.ndarray
    sic_age_h: np.ndarray
    iceberg_age_h: float | None
    calibration: str
    x_m: np.ndarray = default_field(default_factory=lambda: X_M)
    y_m: np.ndarray = default_field(default_factory=lambda: Y_M)
    provenance: Mode = Mode.SYNTHETIC
    assess_icebergs: bool = True
    assess_wind: bool = True
    assess_current: bool = True
    dataset_id: str = "polaris-weddell-fixture-v2"
    model_version: str = "0.2.0"

    @property
    def event(self) -> ScenarioEvent:
        return EVENTS[self.case]


def reserve_fixture() -> dict[str, np.ndarray]:
    """Generate whole validation/test blocks from a separate controlled simulator."""
    rng = np.random.default_rng(26059)
    shape = (96, len(LEADS))
    innovations = rng.normal(size=(3, *shape))
    processes = np.zeros_like(innovations)
    for t in range(1, len(LEADS)):
        processes[..., t] = .89 * processes[..., t - 1] + .456 * innovations[..., t]
    return {
        "common": processes[0],
        "sic_residual": processes[1],
        "berg_residual": processes[2],
        # 24 days between sample issues. All 72 h targets fit within one block.
        "issue_day": np.arange(shape[0]) * 24,
    }


def write_fixture() -> None:
    (ROOT / "data").mkdir(exist_ok=True)
    blocks = reserve_fixture()
    np.savez_compressed(ROOT / "data" / "demo_validation_blocks.npz",
                        common=blocks["common"], sic_residual=blocks["sic_residual"],
                        berg_residual=blocks["berg_residual"], issue_day=blocks["issue_day"])


@lru_cache(maxsize=1)
def fixture() -> dict[str, np.ndarray]:
    path = ROOT / "data" / "demo_validation_blocks.npz"
    if not path.exists():
        return reserve_fixture()
    with np.load(path, allow_pickle=False) as blocks:
        return {name: blocks[name] for name in blocks.files}


def observed_grid() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    peninsula = (X <= (1.7 + 0.42 * Y)) & (Y >= 8)
    island = ((X - 20) ** 2 + (Y - 13) ** 2) <= 1.3
    land = peninsula | island
    restricted = ((X - 10) ** 2 + (Y - 3) ** 2) <= 1.1
    gradient = 0.055 + .23 * np.exp(-((Y - 9.5) / 5.0) ** 2)
    ice_belt = .29 * np.exp(-(((X - 12.5) / 4.0) ** 2 + ((Y - 7.2) / 2.1) ** 2))
    observed = np.where(land, np.nan, gradient + ice_belt + .018 * np.sin(X * .85 + Y * .5))
    return observed, land, restricted


def initial_iceberg_position(case: Case) -> np.ndarray:
    position = np.array([X_M[14], Y_M[9]])
    if case == "update":
        # The issue-time observation corrects an intentional 100 km initialization error.
        position[1] -= 100_000
    return position


def simulated_environment(blocks: np.ndarray, case: Case) -> tuple[np.ndarray, ...]:
    data = fixture()
    common = data["common"][blocks]
    return forcing_environment(common, common, data["sic_residual"][blocks], data["berg_residual"][blocks], case)


def forcing_environment(common: np.ndarray, convergence: np.ndarray, ice_noise: np.ndarray,
                        berg_noise: np.ndarray, case: Case) -> tuple[np.ndarray, ...]:
    """Map coherent forcing and convergence histories to the Weddell fixture."""
    observed, _, _ = observed_grid()
    progress = np.sqrt(LEADS / 72)
    # Shared ice convergence / drift driver, plus contiguous variable-specific residuals.
    wind = np.stack([2.8 + .95 * common, 2.1 + 1.7 * common], axis=-1)
    current = np.stack([.05 + .022 * common, -.23 - .095 * common], axis=-1)
    sensitivity = .35 + .65 * np.exp(-(((X - 13) / 8.0) ** 2 + ((Y - 7.5) / 4.5) ** 2))
    anomaly = (.103 * convergence + .041 * ice_noise) * progress[None]
    sic = persistence(observed, LEADS)[None] + anomaly[..., None, None] * sensitivity
    sic = np.clip(sic, 0, 1)
    # Projected m/s residual drift. Integrating it keeps adjacent positions consistent
    # with the velocity model and preserves the shared forcing dependence.
    drift_residual = berg_noise[..., None] * np.array([.06, -.085])
    iceberg = np.stack([
        physics_drift(initial_iceberg_position(case), LEADS, w, velocity)
        for w, velocity in zip(wind, current + drift_residual)
    ])
    return sic, iceberg, wind, current


@lru_cache(maxsize=24)
def build(case: Case = "initial", method: Pairing = "coupled", seed: int = 59,
          members: int = 24) -> ScenarioSet:
    if not 8 <= members <= 48:
        raise ValueError("Request between 8 and 48 members.")
    observed, land, restricted = observed_grid()
    rng = np.random.default_rng(seed)
    # Fixed time split [0,48) is reserved for training, [48,72) fits residuals,
    # and [72,96) is only evaluated as realized truth.
    fit_indices = np.arange(*FIT_BLOCK_SPAN)
    indices = rng.choice(fit_indices, size=members, replace=members > len(fit_indices))
    sic, berg, wind, current = simulated_environment(indices, case)
    if method == "independent":
        berg = berg[rng.permutation(members)]
    if method == "deterministic":
        sic = persistence(observed, LEADS)[None]
        base = initial_iceberg_position(case)
        berg = constant_velocity(np.stack([base - np.array([5_000, -14_000]), base]),
                                 np.array([-24, 0]), LEADS)[None]
        wind = wind.mean(axis=0, keepdims=True)
        current = current.mean(axis=0, keepdims=True)
    missing = np.zeros_like(land)
    if case == "withheld":
        missing[4:10, 9:18] = True
    ages = np.where((Y >= 12) & ~land, 37.0, 7.0)
    iceberg_age = 59.0 if case == "stale" else 4.0 if case == "update" else 10.0
    key = f"v2|{case}|{method}|{seed}|{members}|{FIT_BLOCK_SPAN}"
    scenario_id = hashlib.sha256(key.encode()).hexdigest()[:16]
    calibration = "deterministic" if method == "deterministic" else "synthetic-validation-only"
    return ScenarioSet(scenario_id, ORIGIN_CASES[case], case, method,
                       tuple(f"{scenario_id}:{i:02}" for i in range(len(sic))),
                       sic, berg, wind, current, np.where(missing, np.nan, observed), land, restricted,
                       missing, ages, iceberg_age, calibration)


def counterfactual(updated: ScenarioSet, previous: ScenarioSet, component: str) -> ScenarioSet:
    if updated.method != previous.method or len(updated.member_ids) != len(previous.member_ids):
        raise ValueError("Counterfactual requires paired model and member positions.")
    # Compare forecast blocks on a common relative lead grid at the update decision,
    # holding the previous initial track state fixed as an explicit intervention.
    scenario_id = f"{updated.id}-{component}-held"
    member_ids = tuple(f"{scenario_id}:{i:02}" for i in range(len(updated.member_ids)))
    if component == "iceberg":
        return replace(updated, id=scenario_id, member_ids=member_ids, iceberg_m=previous.iceberg_m)
    if component == "sea_ice":
        return replace(updated, id=scenario_id, member_ids=member_ids, sic=previous.sic)
    if component != "evidence":
        raise ValueError(f"Unknown counterfactual component: {component}")
    return replace(updated, id=scenario_id, member_ids=member_ids, missing=previous.missing,
                   sic_age_h=previous.sic_age_h, iceberg_age_h=previous.iceberg_age_h,
                   observed_sic=previous.observed_sic)
