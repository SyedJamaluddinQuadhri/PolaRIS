"""Build a small offline SIC verification cube from retained, checksum-audited provider vintages."""

import json
from datetime import date, datetime, timedelta
from urllib.error import HTTPError

import numpy as np
import xarray as xr

from polaris.data import ROOT, sha256, sic_arrays, write_json
from polaris.issued_sic import NRT, release_time
from scripts.acquire_c1 import PACK, Archive

OUT = ROOT / "data/evaluation/scientific_validation/forecast_verification"
RAW = ROOT / "data/raw/verification_sic"


def quality_screen(values, surface, flags, temporal):
    """Use unflagged, uninterpolated water cells on the shared verification grid."""
    return np.where((surface == 50) & (flags == 0) & (temporal == 0), values, np.nan).astype("float32")


def prepare():
    old = json.loads((ROOT / "data/archive/nrt_source_manifest.json").read_text())
    local = json.loads((PACK / "manifest.json").read_text())
    cache = Archive(RAW)
    files = {}
    for r in old["products"]:
        if "valid_date" in r or r["filename"].startswith("sic_pss25"):
            files[r["filename"]] = (
                ROOT / "data/raw/nrt" / r["filename"],
                r["url"],
                r["sha256"],
                r["http_last_modified"],
            )
    for n, r in local.items():
        if n.startswith("sic_pss25"):
            files.setdefault(n, (PACK / n, r["url"], r["sha256"], r["last_modified"]))
    frozen_path = OUT / "inputs.json"
    frozen = json.loads(frozen_path.read_text()) if frozen_path.exists() else {}
    existing = {r["url"]: r for r in frozen.get("records", [])}
    unavailable = list(frozen.get("unavailable", []))
    for i in range(14):
        d = date(2026, 11, 16) + timedelta(days=i)
        name = f"sic_pss25_{d:%Y%m%d}_am2_icdr_v04r00.nc"
        url = NRT + "south/daily/2026/" + name
        if frozen:
            if any(m["url"] == url for m in unavailable):
                continue
            saved = existing[url]
            files[name] = (RAW / name, url, saved["sha256"], saved["modified"])
            continue
        try:
            p = cache.fetch(name, url)
        except HTTPError as e:
            if e.code != 404:
                raise
            unavailable.append({"date": str(d), "url": url, "status": 404})
            continue
        r = cache.records[name]
        files[name] = (p, url, r["sha256"], r["last_modified"])
    with xr.open_dataset(ROOT / "data/archive/nrt_sic_cube.nc", engine="h5netcdf") as ds:
        xs, ys = ds.x.values, ds.y.values
    mask = PACK / "surface-mask.nc"
    if sha256(mask) != local[mask.name]["sha256"]:
        raise ValueError("Changed water mask")
    arrays, records = [], []
    with xr.open_dataset(mask, engine="h5netcdf", mask_and_scale=False) as ancillary:
        for name, (p, url, digest, modified) in sorted(files.items()):
            if not p.exists():
                p = cache.fetch(name, url)
            if sha256(p) != digest:
                raise ValueError("Changed input vintage: " + name)
            day = datetime.strptime(name.split("_")[2], "%Y%m%d").date()
            with xr.open_dataset(p, engine="h5netcdf") as ds:
                end = ds.attrs["time_coverage_end"]
                if not all(np.array_equal(ds[k], ancillary[k]) for k in ("x", "y")):
                    raise ValueError("Grid mismatch")
            values, qa, temporal, created, index = sic_arrays(p, xs, ys, day)
            arrays.append(quality_screen(values, ancillary.surface_type.values[index], qa, temporal))
            release = release_time(created, end, modified)
            records.append(
                {
                    "day": str(day),
                    "url": url,
                    "sha256": digest,
                    "end": end,
                    "created": created,
                    "modified": modified,
                    "available": release.isoformat() if release else None,
                }
            )
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "inputs.npz", sic=arrays, x=xs, y=ys)
    write_json(
        OUT / "inputs.json",
        {
            "records": records,
            "unavailable": unavailable,
            "mask_sha256": sha256(mask),
            "cube_sha256": sha256(OUT / "inputs.npz"),
        },
    )
    print(len(records), "daily vintages;", len(unavailable), "missing targets")


if __name__ == "__main__":
    prepare()
