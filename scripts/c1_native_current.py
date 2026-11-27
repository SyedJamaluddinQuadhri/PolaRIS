"""Read a bounded HDF5 subset from exact, ETag-checked original HTTP ranges."""

import io
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import h5py
import numpy as np


class RangeReader(io.RawIOBase):
    def __init__(self, size: int, get: Callable[[int, int], bytes]):
        self.size = size
        self.get = get
        self.pos = 0
        self.cache: dict[tuple[int, int], bytes] = {}

    def seek(self, offset: int, whence: int = 0) -> int:
        self.pos = (0, self.pos, self.size)[whence] + offset
        return self.pos

    def tell(self) -> int:
        return self.pos

    def readinto(self, buf: Any) -> int:
        start = self.pos
        end = min(start + len(buf), self.size)
        if start >= end:
            return 0
        block = 32_768
        first = start // block * block
        last = min(self.size, (end + block - 1) // block * block) - 1
        if (first, last) not in self.cache:
            if sum(map(len, self.cache.values())) + last - first + 1 > 12_000_000:
                raise ValueError("Native current subset exceeds bounded acquisition budget")
            content = self.get(first, last)
            if len(content) != last - first + 1:
                raise ValueError("Truncated native current byte range")
            self.cache[first, last] = content
        buf[:end-start] = self.cache[first, last][start-first:end-first]
        self.pos = end
        return end - start


def sample_native_current(size: int, get: Callable[[int, int], bytes],
                          points: dict[str, tuple[float, float]], target: datetime) -> list[dict]:
    with h5py.File(RangeReader(size, get), "r") as ds:
        expected = {"longitude": "degrees_east", "latitude": "degrees_north", "depth": "m",
                    "time": "hours since 1950-01-01"}
        for var, unit in expected.items():
            if ds[var].attrs["units"].decode() != unit:
                raise ValueError(f"Unexpected {var} coordinates")
        hours, = ds["time"][:]
        if datetime(1950, 1, 1, tzinfo=UTC) + timedelta(hours=float(hours)) != target:
            raise ValueError("Wrong Copernicus field valid time")
        lon, lat, depth = (ds[n][:] for n in ("longitude", "latitude", "depth"))
        if not (np.all(np.diff(lon) > 0) and np.all(np.diff(lat) > 0) and 0 <= depth[0] <= 1):
            raise ValueError("Unsupported geographic coordinates or shallowest depth")
        result = []
        for berg, (x, y) in points.items():
            if not (lon[0] <= x <= lon[-1] and lat[0] <= y <= lat[-1]):
                raise ValueError("Point outside current domain")
            ix, iy = int(np.argmin(abs(lon - x))), int(np.argmin(abs(lat - y)))
            components: dict[str, float | None] = {}
            for var, direction in (("uo", "eastward"), ("vo", "northward")):
                field = ds[var]
                if (field.attrs["units"].decode() != "m s-1" or field.attrs["standard_name"].decode()
                        != direction + "_sea_water_velocity" or "scale_factor" in field.attrs
                        or "add_offset" in field.attrs or field.shape != (1, len(depth), len(lat), len(lon))):
                    raise ValueError("Unexpected native velocity definition")
                v = float(field[0, 0, iy, ix])
                fill = np.asarray(field.attrs["_FillValue"]).item()
                components[var] = v if np.isfinite(v) and v != fill else None
            result.append({"berg": berg, "lon": float(lon[ix]), "lat": float(lat[iy]),
                           "depth_m": float(depth[0]), **components})
        return result
