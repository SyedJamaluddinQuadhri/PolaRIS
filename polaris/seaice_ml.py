"""Optional CPU temporal CNN benchmark on the retrospective NOAA/NSIDC pilot."""

import json
from pathlib import Path

import numpy as np
import torch
import xarray as xr
from torch import nn

from polaris.data import write_json
from polaris.evaluate import sample_metrics
from polaris.forecast import calibration_metrics, empirical_radius, masked_ssim

HORIZONS = (24, 72, 168)
HISTORY = 3
SEED = 26059
EPOCHS = 70


class TemporalCNN(nn.Module):
    """Three observation dates and masks as channels, with a persistence skip."""

    def __init__(self) -> None:
        super().__init__()
        head = nn.Conv2d(16, len(HORIZONS), 1)
        nn.init.zeros_(head.weight)
        if head.bias is not None:
            nn.init.zeros_(head.bias)
        self.residual = nn.Sequential(
            nn.Conv2d(HISTORY * 2, 16, 3, padding=1),
            nn.GELU(),
            nn.Conv2d(16, 16, 3, padding=1),
            nn.GELU(),
            head,
        )

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        last = inputs[:, HISTORY - 1:HISTORY]
        return torch.clamp(last + self.residual(inputs), 0, 1)


def cases(sic: np.ndarray, indices: list[int]) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    if not indices or min(indices) < HISTORY - 1 or max(indices) + max(HORIZONS) // 24 >= len(sic):
        raise ValueError("CNN cases need full chronological input and target windows.")
    history = np.stack([sic[i - HISTORY + 1:i + 1] for i in indices])
    targets = np.stack([sic[[i + lead // 24 for lead in HORIZONS]] for i in indices])
    mask = np.isfinite(targets) & np.isfinite(history[:, -1:]).repeat(len(HORIZONS), axis=1)
    inputs = np.concatenate([np.nan_to_num(history), np.isfinite(history)], axis=1).astype("float32")
    return torch.from_numpy(inputs), torch.from_numpy(np.nan_to_num(targets)), torch.from_numpy(mask)


def archive_inputs(archive: Path) -> tuple[np.ndarray, dict[str, list[int]]]:
    splits = json.loads((archive / "split_manifest.json").read_text())
    with xr.open_dataset(archive / "feature_cube.nc", engine="h5netcdf") as cube:
        date_index = {str(day)[:10]: i for i, day in enumerate(cube.time.values)}
        sic = cube.feature_cube.sel(feature="sic").values
    indices = {name: [date_index[day] for day in split["issue_dates"] if date_index[day] >= HISTORY - 1]
               for name, split in splits.items()}
    return sic, indices


def train_archive_cnn(archive: Path) -> dict:
    """Train fixed epochs on the train split, calibrate on validation, evaluate once on test."""
    torch.set_num_threads(2)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    sic, indices = archive_inputs(archive)
    train = cases(sic, indices["train"])
    model = TemporalCNN()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    batch_size = 8
    generator = torch.Generator().manual_seed(SEED)
    model.train()
    for _ in range(EPOCHS):
        for idx in torch.randperm(len(train[0]), generator=generator).split(batch_size):
            inputs, targets, valid = (array[idx] for array in train)
            prediction = model(inputs)
            loss = (prediction[valid] - targets[valid]).square().mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    report = cnn_metrics(model, sic, indices)
    torch.save(model.state_dict(), archive / "sic_temporal_cnn.pt")
    write_json(archive / "sic_temporal_cnn_metrics.json", report)
    return report


def replay_cached(archive: Path) -> dict:
    torch.set_num_threads(2)
    sic, indices = archive_inputs(archive)
    model = TemporalCNN()
    model.load_state_dict(torch.load(archive / "sic_temporal_cnn.pt", map_location="cpu", weights_only=True))
    return cnn_metrics(model, sic, indices)


def cnn_metrics(model: TemporalCNN, sic: np.ndarray, indices: dict[str, list[int]]) -> dict:
    model.eval()

    def predict(name: str) -> tuple[np.ndarray, np.ndarray]:
        inputs, targets, valid = cases(sic, indices[name])
        with torch.no_grad():
            prediction = model(inputs).numpy()
        return np.where(valid.numpy(), targets.numpy(), np.nan), np.where(valid.numpy(), prediction, np.nan)

    validation, val_prediction = predict("validation")
    test, test_prediction = predict("test")
    results = {}
    for i, lead in enumerate(HORIZONS):
        estimate = test_prediction[:, i]
        target = test[:, i]
        metrics = sample_metrics(target - estimate)
        metrics["ssim"] = masked_ssim(target, estimate)
        for nominal in (.80, .95):
            radius = empirical_radius(validation[:, i] - val_prediction[:, i], nominal)
            metrics[f"interval_{int(nominal * 100)}"] = {
                "validation_radius": radius,
                **calibration_metrics(target, np.maximum(0, estimate - radius),
                                      np.minimum(1, estimate + radius), nominal),
            }
        results[str(lead)] = metrics
    report = {
        "mode": "archival-observation-date",
        "model": "SIC-1 masked temporal CNN with persistence residual",
        "torch_version": str(torch.__version__),
        "seed": SEED,
        "epochs": EPOCHS,
        "issues": {name: len(case_indices) for name, case_indices in indices.items()},
        "sic_by_lead_hours": results,
        "limitations": ["One retrospective regional window. No forcing channels.",
                        "No verified original publication dates. Research model only."],
    }
    return report
