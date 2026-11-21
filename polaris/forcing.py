"""Regrid downloaded provider NetCDF subsets without temporal gap filling."""

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer

from polaris.data import Mode, config, sha256, write_json

ERA5_URL = "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels"
GLORYS_URL = "https://data.marine.copernicus.eu/product/GLOBAL_MULTIYEAR_PHY_001_030/description"


def nearest_indices(grid: np.ndarray, targets: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if grid.ndim != 1 or grid.size < 2 or not (np.diff(grid) > 0).all():
        raise ValueError("Source coordinates must be increasing and distinct.")
    higher = np.clip(np.searchsorted(grid, targets), 0, grid.size - 1)
    lower = np.maximum(0, higher - 1)
    selected = np.where(np.abs(grid[lower] - targets) <= np.abs(grid[higher] - targets), lower, higher)
    supported = (targets >= grid[0]) & (targets <= grid[-1])
    return selected, supported


def provider_grid(path: Path, names: dict[str, str], longitude: np.ndarray, latitude: np.ndarray) -> xr.Dataset:
    with xr.open_dataset(path, engine="h5netcdf") as source:
        if "valid_time" in source.dims:
            source = source.rename(valid_time="time")
        source = source.sortby(["latitude", "longitude"])
        lons = source.longitude.to_numpy()
        target_x = longitude % 360 if lons.min() >= 0 else longitude
        xi, x_ok = nearest_indices(lons, target_x)
        yi, y_ok = nearest_indices(source.latitude.to_numpy(), latitude)
        sample = {
            "latitude": xr.DataArray(yi, dims=("y", "x")),
            "longitude": xr.DataArray(xi, dims=("y", "x")),
        }
        data = {}
        for output, variable in names.items():
            field = source[variable]
            if "depth" in field.dims:
                if float(field.depth.min()) > 5:
                    raise ValueError("Ocean subset does not contain a near-surface level.")
                field = field.sel(depth=field.depth.min(), drop=True)
            if set(field.dims) != {"time", "latitude", "longitude"}:
                raise ValueError(f"Provider field {variable} has unexpected dimensions.")
            units = str(field.attrs.get("units", "")).replace(" ", "")
            if units not in {"m/s", "ms**-1", "ms-1", "ms^-1"}:
                raise ValueError(f"Provider field {variable} has unsupported velocity units.")
            values = field.transpose("time", "latitude", "longitude").isel(sample).to_numpy()
            data[output] = (("time", "y", "x"), np.where(x_ok & y_ok, values, np.nan), {"units": "m/s"})
        time = pd.DatetimeIndex(source.time.values)
        if time.hasnans or time.has_duplicates or not time.is_monotonic_increasing:
            raise ValueError("Provider timestamps must be increasing, distinct and finite.")
        return xr.Dataset(data, coords={"time": time})


def align_reanalysis(era5: Path, glorys: Path, output: Path) -> dict:
    """Keep native timestamps and represent mismatches as missing in the outer join."""
    region = config("region")
    west, south, east, north = region["historical_bounds_m"]
    x = np.arange(west, east + 1, region["step_m"])
    y = np.arange(south, north + 1, region["step_m"])
    lon, lat = Transformer.from_crs(3031, 4326, always_xy=True).transform(*np.meshgrid(x, y))
    wind = provider_grid(era5, {"wind_east": "u10", "wind_north": "v10"}, lon, lat)
    current = provider_grid(glorys, {"current_east": "uo", "current_north": "vo"}, lon, lat)
    aligned = xr.merge([wind, current], join="outer").assign_coords(x=x, y=y)
    aligned = aligned.assign_coords(available_at=("time", np.full(
        aligned.sizes["time"], np.datetime64("NaT", "ns"), dtype="datetime64[ns]")))
    aligned.attrs.update(crs=region["crs"], source_kind="reanalysis", mode=Mode.PRESCRIBED.value,
                         interpolation="nearest spatial only, outside subset masked, exact times only")
    aligned.x.attrs["units"] = aligned.y.attrs["units"] = "m"
    aligned.to_netcdf(output, engine="h5netcdf")
    summary = {
        "mode": Mode.PRESCRIBED.value,
        "processed_at": datetime.now(UTC).isoformat(),
        "product_sha256": sha256(output),
        "available_at": "unknown for every timestamp",
        "source_subsets": [{"file": path.name, "sha256": sha256(path), "product_url": url,
                            "retrieval_metadata": json.loads(path.with_suffix(path.suffix + ".json").read_text())
                            if path.with_suffix(path.suffix + ".json").exists() else None}
                           for path, url in ((era5, ERA5_URL), (glorys, GLORYS_URL))],
    }
    write_json(output.with_suffix(".manifest.json"), summary)
    return summary
