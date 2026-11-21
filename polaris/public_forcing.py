"""Retrieve bounded regional fields from provider-published public Zarr v2 assets."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from time import sleep
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
import xarray as xr
from numcodecs import get_codec
from pyproj import Transformer

from polaris.data import Mode, config, sha256, write_json
from polaris.forcing import nearest_indices

GOOGLE = "https://storage.googleapis.com/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
GLORYS_STAC = (
    "https://stac.marine.copernicus.eu/metadata/GLOBAL_MULTIYEAR_PHY_001_030/"
    "cmems_mod_glo_phy_my_0.083deg_P1D-m_202311/dataset.stac.json"
)
WIND = {"wind_east": "10m_u_component_of_wind", "wind_north": "10m_v_component_of_wind"}
CURRENT = {"current_east": "uo", "current_north": "vo"}


def download(url: str) -> tuple[bytes, dict]:
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "PolaRIS research/0.2"}), timeout=35) as response:
                body = response.read(12_000_001)
                if len(body) > 12_000_000:
                    raise ValueError(f"Object exceeds the pilot retrieval size limit: {url}")
                return body, {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
                              "retrieved_at": datetime.now(UTC).isoformat(),
                              "etag": response.headers.get("ETag"),
                              "last_modified": response.headers.get("Last-Modified")}
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (TimeoutError, URLError):
            if attempt == 2:
                raise
        sleep(.5 * (attempt + 1))
    raise RuntimeError(f"Retrieval failed: {url}")


class PublicStore:
    def __init__(self, url: str):
        self.url = url.rstrip("/")
        self.records: dict[str, dict] = {}

    def read(self, key: str) -> bytes:
        body, record = download(f"{self.url}/{key}")
        self.records[key] = record
        return body

    def array(self, name: str) -> "Array":
        return Array(self, name, json.loads(self.read(f"{name}/.zarray")),
                     json.loads(self.read(f"{name}/.zattrs")))


class Array:
    def __init__(self, store: PublicStore, name: str, meta: dict, attrs: dict):
        if (meta["zarr_format"] != 2 or meta["order"] != "C" or meta["filters"]
                or meta["compressor"]["id"] != "blosc"):
            raise ValueError(f"Unsupported public array encoding: {name}")
        self.store, self.name, self.attrs = store, name, attrs
        self.dims = tuple(attrs["_ARRAY_DIMENSIONS"])
        self.shape, self.chunks = tuple(meta["shape"]), tuple(meta["chunks"])
        self.dtype = np.dtype(meta["dtype"])
        self.separator = meta.get("dimension_separator", ".")
        self.fill = meta["fill_value"]
        self.compressor = get_codec(meta["compressor"])

    def chunk(self, indices: tuple[int, ...]) -> np.ndarray:
        key = f"{self.name}/{self.separator.join(map(str, indices))}"
        values = self.compressor.decode(self.store.read(key))
        flat = np.frombuffer(values, dtype=self.dtype)
        edge = tuple(min(size - i * chunk, chunk) for size, chunk, i in
                     zip(self.shape, self.chunks, indices, strict=True))
        return flat.reshape(self.chunks if flat.size == np.prod(self.chunks) else edge)

    def coordinate(self) -> np.ndarray:
        if len(self.shape) != 1:
            raise ValueError(f"Expected a one-dimensional coordinate: {self.name}")
        chunk_count = (self.shape[0] + self.chunks[0] - 1) // self.chunks[0]
        with ThreadPoolExecutor(max_workers=8) as pool:
            pieces = list(pool.map(self.chunk, [(i,) for i in range(chunk_count)]))
        return np.concatenate(pieces)[:self.shape[0]]

    def surface(self, index: int, yi: np.ndarray, xi: np.ndarray, surface_level: int = 0) -> np.ndarray:
        if self.dims not in (("time", "latitude", "longitude"),
                             ("time", "elevation", "latitude", "longitude")) or self.chunks[0] != 1:
            raise ValueError(f"Unexpected public vector array layout: {self.name}")
        depth_chunk = (surface_level // self.chunks[1],) if len(self.dims) == 4 else ()
        depth_local = (surface_level % self.chunks[1],) if len(self.dims) == 4 else ()
        cy, cx = self.chunks[-2:]
        groups_y, groups_x = yi // cy, xi // cx
        output = np.full(yi.shape, np.nan, dtype=np.float32)
        for dy, dx in product(np.unique(groups_y), np.unique(groups_x)):
            use = (groups_y == dy) & (groups_x == dx)
            if not use.any():
                continue
            tile = self.chunk((index, *depth_chunk, int(dy), int(dx)))[(0, *depth_local)]
            raw = tile[yi[use] % cy, xi[use] % cx]
            scaled = raw.astype(np.float32) * self.attrs.get("scale_factor", 1) + self.attrs.get("add_offset", 0)
            if isinstance(self.fill, (int, float)):
                scaled[raw == self.fill] = np.nan
            output[use] = scaled
        return output


def source_indices(values: np.ndarray, target: np.ndarray) -> np.ndarray:
    order = np.argsort(values)
    sorted_values = values[order]
    idx, supported = nearest_indices(sorted_values, target)
    if not supported.all():
        raise ValueError("Regional grid extends beyond the public source coordinates.")
    return order[idx]


def source_times(store: PublicStore) -> pd.DatetimeIndex:
    array = store.array("time")
    unit, origin = array.attrs["units"].split(" since ", 1)
    if unit != "hours":
        raise ValueError(f"Unexpected time units: {array.attrs['units']}")
    times = pd.DatetimeIndex(pd.Timestamp(origin) + pd.to_timedelta(array.coordinate(), unit="h"))
    if times.hasnans or times.has_duplicates or not times.is_monotonic_increasing:
        raise ValueError("Public forcing times must be ordered, distinct and finite.")
    return times


def extract(store: PublicStore, names: dict[str, str], native_times: pd.DatetimeIndex,
            requested: pd.DatetimeIndex, lon: np.ndarray, lat: np.ndarray) -> dict[str, np.ndarray]:
    indices = native_times.get_indexer(requested)
    if (indices < 0).any():
        raise ValueError(f"Requested time not present in {store.url}: {requested[indices < 0].tolist()}")
    source_lon = store.array("longitude").coordinate()
    source_lat = store.array("latitude").coordinate()
    target_lon = lon % 360 if source_lon.min() >= 0 else lon
    yi, xi = source_indices(source_lat, lat), source_indices(source_lon, target_lon)
    arrays = {output: store.array(name) for output, name in names.items()}
    for array in arrays.values():
        units = array.attrs["units"].replace(" ", "")
        if units not in {"m/s", "ms**-1", "ms-1", "ms^-1"}:
            raise ValueError(f"Unexpected velocity units in {array.name}")
    surface_level = 0
    if any("elevation" in array.dims for array in arrays.values()):
        level = store.array("elevation").coordinate()
        if not np.isfinite(level).all() or np.min(np.abs(level)) > 1:
            raise ValueError("The ocean archive has no supported near-surface level.")
        surface_level = int(np.argmin(np.abs(level)))

    def receive(task: tuple[str, int, int]) -> tuple[str, int, np.ndarray]:
        name, index, ordinal = task
        return name, ordinal, arrays[name].surface(index, yi, xi, surface_level)

    values = {name: np.full((len(requested), *lon.shape), np.nan, dtype=np.float32) for name in names}
    with ThreadPoolExecutor(max_workers=10) as pool:
        tasks = [(name, int(index), ordinal) for name in names for ordinal, index in enumerate(indices)]
        for name, ordinal, field in pool.map(receive, tasks):
            values[name][ordinal] = field
    return values


def retrieve_public(output: Path) -> dict:
    region = config("region")
    collection, discovery = download(GLORYS_STAC)
    asset = json.loads(collection)["assets"]["timeChunked"]["href"]
    if not asset.startswith("https://s3.waw3-1.cloudferro.com/mdl-arco-time-025/"):
        raise ValueError("Unexpected Copernicus Marine asset host.")
    era, ocean = PublicStore(GOOGLE), PublicStore(asset)
    releases = {"ERA5": json.loads(era.read(".zattrs")), "GLORYS12V1": json.loads(ocean.read(".zattrs"))}
    ocean_time = source_times(ocean)
    era_time = source_times(era)
    days = pd.date_range(region["historical_start"], region["historical_end"])
    selected = ocean_time[(ocean_time >= days[0]) & (ocean_time < days[-1] + pd.Timedelta(days=1))]
    if not selected.normalize().equals(days):
        raise ValueError("GLORYS does not contain exactly the requested pilot dates.")

    west, south, east, north = region["historical_bounds_m"]
    x = np.arange(west, east + 1, region["step_m"])
    y = np.arange(south, north + 1, region["step_m"])
    lon, lat = Transformer.from_crs(3031, 4326, always_xy=True).transform(*np.meshgrid(x, y))
    with ThreadPoolExecutor(max_workers=2) as pool:
        wind = pool.submit(extract, era, WIND, era_time, selected, lon, lat)
        currents = pool.submit(extract, ocean, CURRENT, ocean_time, selected, lon, lat)
        fields = {**wind.result(), **currents.result()}
    grid = xr.Dataset(
        {name: (("time", "y", "x"), values, {"units": "m/s"}) for name, values in fields.items()},
        coords={"time": selected, "y": y, "x": x,
                "available_at": ("time", np.full(len(selected), np.datetime64("NaT", "ns")))},
        attrs={"crs": region["crs"], "source_kind": "reanalysis", "mode": Mode.PRESCRIBED.value,
               "interpolation": "nearest native source cell. ERA5 hour matched exactly to GLORYS valid time.",
               "data_lineage": "Google ARCO ERA5 v3 and Copernicus Marine GLORYS12V1 daily surface currents",
               "availability": "Original publication times unavailable. Excluded from realistic replay."},
    )
    grid.x.attrs["units"] = grid.y.attrs["units"] = "m"
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_suffix(".tmp.nc")
    encoding: dict[str, Any] = {name: {"compression": "gzip", "compression_opts": 4} for name in fields}
    grid.to_netcdf(staging, engine="h5netcdf", encoding=encoding)
    staging.replace(output)
    summary = {
        "mode": Mode.PRESCRIBED.value, "output": output.name, "sha256": sha256(output),
        "valid_start": selected[0].isoformat(), "valid_end": selected[-1].isoformat(), "time_steps": len(selected),
        "region": region["id"], "public_stac_record": discovery, "provider_attributes": releases,
        "fields": {key: {"units": "m/s", "valid_values": int(np.isfinite(value).sum())}
                   for key, value in fields.items()},
        "sources": {store.url: [store.records[key] for key in sorted(store.records)] for store in (era, ocean)},
        "availability": "Unknown for every historic time. Prescribed forcing only.",
    }
    write_json(output.with_suffix(".manifest.json"), summary)
    return summary
