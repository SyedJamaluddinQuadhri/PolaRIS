"""Check the first frozen midnight issue and 24 h lead using bounded public archive reads.

Requires GDAL CLI tools and h5py/fsspec with HTTP support for this online diagnostic.
"""

import argparse
import json
import subprocess
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import numpy as np
import xarray as xr
from pyproj import Transformer

from polaris.data import ROOT, sha256, write_json


def get_messages(index: str, forecast_hour: int) -> dict[str, tuple[int, int]]:
    lines = [line.split(":") for line in index.splitlines()]
    result = {}
    for entry, following in zip(lines, lines[1:]):
        if entry[3:6] in ([c, "10 m above ground", f"{forecast_hour} hour fcst"] for c in ("UGRD", "VGRD")):
            begin, end = int(entry[1]), int(following[1]) - 1
            if entry[3] in result or not 0 < end - begin < 8_000_000:
                raise ValueError("Ambiguous or oversized wind message.")
            result[entry[3]] = (begin, end)
    if set(result) != {"UGRD", "VGRD"}:
        raise ValueError("Both 10 m wind components are required.")
    return result


def verify_object(row: dict) -> None:
    issue = datetime.fromisoformat(row["benchmark_issue_at"])
    with urlopen(Request(row["url"], method="HEAD"), timeout=20) as response:
        if (not row["eligible_by_issue"] or response.headers["ETag"] != row["etag"]
                or int(response.headers["Content-Length"]) != row["bytes"]
                or parsedate_to_datetime(response.headers["Last-Modified"]) > issue):
            raise ValueError("Live object differs from the eligible archived vintage.")


def inspect_wind(row: dict, locations: list[dict]) -> dict:
    verify_object(row)
    with urlopen(row["url"] + ".idx", timeout=20) as src:
        body = src.read(200_001)
    if len(body) > 200_000:
        raise ValueError("Unexpected GFS index size.")
    ranges = get_messages(body.decode(), row["forecast_hour"])
    with TemporaryDirectory() as directory:
        path = Path(directory) / "wind.grib2"
        with path.open("wb") as target:
            for component in ("UGRD", "VGRD"):
                a, b = ranges[component]
                request = Request(row["url"], headers={"Range": f"bytes={a}-{b}", "If-Match": row["etag"]})
                with urlopen(request, timeout=30) as source:
                    chunk = source.read(b - a + 2)
                    if (source.status != 206 or source.headers["Content-Range"] != f"bytes {a}-{b}/{row['bytes']}"
                            or source.headers["ETag"] != row["etag"] or len(chunk) != b - a + 1):
                        raise ValueError("Unexpected partial GFS response.")
                    target.write(chunk)
        info = json.loads(subprocess.check_output(["gdalinfo", "-json", str(path)]))
        epoch = int(datetime.fromisoformat(row["valid_at"]).timestamp())
        cycle = int(datetime.fromisoformat(row["forecast_cycle_at"]).timestamp())
        for band, variable in zip(info["bands"], ("UGRD", "VGRD"), strict=True):
            meta = band["metadata"][""]
            if (meta["GRIB_ELEMENT"] != variable or meta["GRIB_UNIT"] != "[m/s]"
                    or int(meta["GRIB_VALID_TIME"].split()[0]) != epoch
                    or int(meta["GRIB_REF_TIME"].split()[0]) != cycle):
                raise ValueError("Decoded GRIB variable, units, cycle or valid time disagree.")
        coords = "".join(f"{p['lon']} {p['lat']}\n" for p in locations)
        output = subprocess.check_output(["gdallocationinfo", "-wgs84", "-valonly", str(path)],
                                         input=coords, text=True)
        values = np.array([float(item) for item in output.split()]).reshape(len(locations), 2)
        if not np.isfinite(values).all() or any(
            (values[:, i] == band.get("noDataValue")).any() for i, band in enumerate(info["bands"])
        ):
            raise ValueError("A corridor endpoint lacks decoded wind.")
        return {"source": row, "sha256_two_messages": sha256(path), "byte_ranges": ranges,
                "native_grid_sampling": "nearest pixel at each fixed corridor endpoint",
                "endpoints": [{**p, "u_m_s": uv[0], "v_m_s": uv[1]} for p, uv in zip(locations, values, strict=True)]}


def inspect_ocean(row: dict) -> dict:
    import fsspec
    import h5py

    verify_object(row)
    fs = fsspec.filesystem("http", client_kwargs={"trust_env": True})
    with fs.open(row["url"], block_size=32_768, cache_type="blockcache", size=row["bytes"],
                 headers={"If-Match": row["etag"]}) as remote, h5py.File(remote) as data:
        variables = {}
        for key, ds in data.items():
            if ds.ndim != 3:
                continue
            title = ds.attrs.get("long_name", b"")
            variables[key] = title.decode().strip() if isinstance(title, bytes) else str(title)
    return {"source": row, "three_dimensional_datasets": variables}


def run() -> dict:
    archive = ROOT / "data/archive"
    records = json.loads((archive / "operational_archive_audit.json").read_text())["forecast_objects"]
    first = min(row["benchmark_issue_at"] for row in records)
    rows = {r["provider"]: r for r in records if r["benchmark_issue_at"] == first and r["benchmark_lead_hours"] == 24}
    config_file = ROOT / "data/evaluation/phase2/archived-midnight/nrt_route_metrics.json"
    corridors = json.loads(config_file.read_text())["corridors"]
    project = Transformer.from_crs("EPSG:3031", "EPSG:4326", always_xy=True)
    locations = []
    with xr.open_dataset(archive / "nrt_sic_cube.nc", engine="h5netcdf") as cube:
        for name, ends in corridors.items():
            for endpoint in ("start", "goal"):
                y, x = ends[endpoint]
                lon, lat = project.transform(float(cube.x[x]), float(cube.y[y]))
                locations.append({"corridor": name, "endpoint": endpoint, "cell": [y, x], "lon": lon, "lat": lat})
    return {"scope": "First frozen midnight issue at 24 h only", "wind": inspect_wind(rows["GFS"], locations),
            "ocean": inspect_ocean(rows["RTOFS"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, report)
    print(report["wind"]["sha256_two_messages"], len(report["wind"]["endpoints"]), report["ocean"]["three_dimensional_datasets"])
