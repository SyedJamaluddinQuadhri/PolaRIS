"""Acquire or replay short-lead RTOFS native patches and Sentinel-1 scene metadata."""

import argparse
import html
import json
import re
import struct
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from zipfile import ZipFile

import h5py
import numpy as np
from pyproj import CRS, Transformer

from polaris.c1_acquisition import forecast_clock_ok
from polaris.data import ROOT, config, sha256, write_json
from scripts.acquire_c1 import PACK, Archive, development_current_points
from scripts.c1_native_current import RangeReader
from scripts.verify_c1_acquisition import verify_manifest

SOURCE = ROOT / "data/acquisition/c1_followup"
OUT = ROOT / "data/evaluation/scientific_validation/c1_followup.json"
CATALOG = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products?"
KERCHUNK = "https://noaa-nodd-kerchunk-pds.s3.amazonaws.com/"
NOMADS = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtofs/prod"
MIRRORS = {"2212": 52330, "2246": 53563, "2252": 53886, "2278": 54538}


def scene_url(lon: float, lat: float, issue: datetime) -> str:
    start, end = issue - timedelta(hours=96), issue + timedelta(hours=72)
    def when(t: datetime) -> str:
        return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    expr = ("Collection/Name eq 'SENTINEL-1' and contains(Name,'_GRD') and "
            f"ContentDate/End ge {when(start)} and ContentDate/Start le {when(end)} and "
            f"OData.CSC.Intersects(area=geography'SRID=4326;POINT({lon} {lat})')")
    return CATALOG + urlencode({"$filter": expr, "$select": "Id,Name,ContentDate,PublicationDate,GeoFootprint",
                                "$orderby": "ContentDate/Start asc", "$top": 100, "$count": "true"})


def scene_check(doc: dict, issue: datetime, leads: list[int]) -> dict:
    items = doc["value"]
    if "@odata.nextLink" in doc or len(items) != doc["@odata.count"] or len({r["Id"] for r in items}) != len(items):
        raise ValueError("Incomplete or duplicate scene census")
    available = []
    targets: dict[str, list[str]] = {str(h): [] for h in leads}
    for row in items:
        start, end = (datetime.fromisoformat(row["ContentDate"][k]) for k in ("Start", "End"))
        published = datetime.fromisoformat(row["PublicationDate"])
        if not start <= end <= published or not row["GeoFootprint"] or "_GRD" not in row["Name"]:
            raise ValueError("Invalid scene timing, footprint or product")
        if issue - timedelta(hours=96) <= start <= end <= published <= issue:
            available.append(row["Id"])
        for h in leads:
            if start <= issue + timedelta(hours=h) <= end:
                targets[str(h)].append(row["Id"])
    return {"scene_count": len(items), "issue_available_scene_ids": available, "target_scene_ids": targets}


def broadcast(path: Path, number: str) -> dict:
    # Read the verbatim bulletin and discard all summaries and structured page metadata.
    raw = path.read_text()
    match = re.search(rf'<div id="content-{MIRRORS[number]}"[^>]*>(.*?)</div>', raw, re.I | re.S)
    if not match:
        raise ValueError("Missing verbatim bulletin")
    body = html.unescape(re.sub(r"<[^>]+>", " ", match[1]))
    text = " ".join(body.split())
    receipt = re.search(r'Received:\s*<time datetime="([^"]+)"', raw, re.I)
    title = re.search(r"<title>(.*?)</title>", raw)
    if not receipt or not title or number+"/26" not in title[1] or "ICEBERGS" not in text:
        raise ValueError("Unexpected HYDROLANT bulletin identity")
    date = datetime.fromisoformat(receipt[1])
    records = re.findall(r"\b(D33[A-Z]),?\s+(\d{2}-[\d.]+S)\s+(\d{3}-[\d.]+W)", text)
    return {"warning": number, "mirror_received_utc": date.isoformat(), "positions_as_printed": records,
            "verbatim": text}


def parent_metadata(url: str) -> dict:
    with urlopen(Request(url, method="HEAD"), timeout=25) as r:
        return {"url": url, "size": int(r.headers["Content-Length"]), "modified": r.headers["Last-Modified"],
                "obtained": datetime.now(UTC).isoformat()}


def native_patch(file: h5py.File, points: dict, target: datetime) -> dict:
    clock = file["MT"]
    if (clock.attrs["units"] != b"days since 1900-12-31 00:00:00" or clock.attrs["calendar"] != b"standard"
            or datetime(1900, 12, 31, tzinfo=UTC) + timedelta(days=float(clock[0])) != target
            or list(file["Layer"][:]) != [1]):
        raise ValueError("Wrong forecast valid time or model layer")
    lon, lat = file["Longitude"], file["Latitude"]
    if (lon.attrs["units"] != b"degrees_east" or lat.attrs["units"] != b"degrees_north"
            or lon.shape != lat.shape or lon.shape != (3298, 4500)):
        raise ValueError("Unexpected RTOFS navigation grid")
    # The southern tile is rectilinear. Verify the actual two-dimensional local coordinates below.
    xaxis = lon[0, :].astype(float)
    yaxis = lat[:lat.chunks[0], 0].astype(float)
    if np.any(np.diff(xaxis) <= 0) or np.any(np.diff(yaxis) <= 0):
        raise ValueError("Unsupported southern grid geometry")
    indices = {}
    for berg, (x, y) in points.items():
        x = (x - xaxis[0]) % 360 + xaxis[0]
        if not (xaxis[1] <= x <= xaxis[-2] and yaxis[1] <= y <= yaxis[-2]):
            raise ValueError("Location outside supported southern grid")
        indices[berg] = int(np.argmin(abs(yaxis-y))), int(np.argmin(abs(xaxis-x)))
    yy, xx = zip(*indices.values(), strict=True)
    ys, xs = slice(min(yy)-1, max(yy)+2), slice(min(xx)-1, max(xx)+2)
    lons, lats = lon[ys, xs], lat[ys, xs]
    if not (np.allclose(lons, xaxis[None, xs], rtol=0, atol=1e-4)
            and np.allclose(lats, yaxis[ys, None], rtol=0, atol=1e-4)):
        raise ValueError("Local two-dimensional grid disagrees with sampling axes")
    output = {}
    pair = np.ones(lons.shape, dtype=bool)
    for key, direction in (("u_velocity", "eastward"), ("v_velocity", "northward")):
        v = file[key]
        if (v.attrs["standard_name"].decode() != direction + "_sea_water_velocity"
                or v.attrs["units"] != b"m/s" or v.attrs["coordinates"] != b"Longitude Latitude Date"
                or v.shape != (1, 1, *lon.shape) or "scale_factor" in v.attrs or "add_offset" in v.attrs):
            raise ValueError("Wrong physical vector or native units")
        a = v[0, 0, ys, xs]
        ok = np.isfinite(a) & (a != np.asarray(v.attrs["_FillValue"]).item())
        masked = a.astype(object)
        masked[~ok] = None
        output[key] = masked.tolist()
        pair &= ok
    return {"layer": 1, "units": "m/s", "longitude_east": ((xaxis[xs]+180) % 360 - 180).tolist(),
            "latitude_north": yaxis[ys].tolist(), "native_yx_origin": [ys.start, xs.start],
            **output, "valid_vector_cells": int(pair.sum()), "total_cells": int(pair.size),
            "sampled_positions": {k: {"native_yx": [y, x], "has_vector": bool(pair[y-ys.start, x-xs.start])}
                                  for k, (y, x) in indices.items()}}


def chart_sites(meta: dict, chunk: Callable[[int, int], bytes]) -> dict:
    with ZipFile(RangeReader(meta["size"], chunk)) as archive:
        layer, = [n[:-4] for n in archive.namelist() if "_posicion_tempanos_" in n and n.endswith(".dbf")]
        db, shp, prj = (archive.read(layer+ext) for ext in (".dbf", ".shp", ".prj"))
    headersize, width = struct.unpack_from("<HH", db, 8)
    fields = [(db[i:i+11].split(b"\0")[0].decode(), db[i+16]) for i in range(32, headersize-1, 32)]
    names = [n for n, _ in fields]
    if names != ["id", "NAME"] or struct.unpack_from("<i", shp, 32)[0] != 1:
        raise ValueError("Unexpected SHN point schema")
    crs = CRS.from_wkt(prj.decode())
    project = Transformer.from_crs(crs, 4326, always_xy=True)
    count = int.from_bytes(db[4:8], "little")
    sites = {}
    offset = 100
    for i in range(count):
        start = headersize + i*width
        rec, words = struct.unpack_from(">ii", shp, offset)
        if rec != i+1 or words != 10 or struct.unpack_from("<i", shp, offset+8)[0] != 1:
            raise ValueError("Invalid shape record")
        xy = struct.unpack_from("<dd", shp, offset+12)
        offset += 8+2*words
        if db[start:start+1] == b"*":
            continue
        name = db[start+1+fields[0][1]:start+width].decode().strip()
        if name in ("D33A", "D33D"):
            if name in sites:
                raise ValueError("Duplicate named shape")
            sites[name] = list(project.transform(*xy))
    if offset != len(shp):
        raise ValueError("Misaligned DBF and point records")
    return {"layer": layer, "crs": crs.to_string(), "publication_proxy": meta["modified"],
            "attribute_fields": names, "chart_sites_lon_lat": sites, "feature_observation_times": None}


def run(root: Path, output: Path, online: bool) -> dict:
    cfg, old = config("c1_source_followup"), config("c1_acquisition")
    a = Archive(root)
    if not online:
        verify_manifest(root)

    def asset(name: str, url: str, interval: tuple[int, int] | None = None) -> Path:
        if not online and name not in a.records:
            raise ValueError(f"Missing offline evidence {name}")
        return a.fetch(name, url, interval)

    def ranged(prefix: str, url: str) -> tuple[dict, Callable[[int, int], bytes]]:
        # A filtered HEAD record retains the input vintage without transient session cookies.
        name = prefix+"-metadata.json"
        p = root / name
        if online and not p.exists():
            meta = parent_metadata(url)
            write_json(p, meta)
            a.records[name] = {"method": "HEAD", "url": url, "range": None, "last_modified": meta["modified"],
                               "retrieved_at": meta["obtained"], "bytes": p.stat().st_size, "sha256": sha256(p)}
            write_json(a.manifest, a.records)
        meta = json.loads(p.read_text())
        if meta["url"] != url or sha256(p) != a.records[name]["sha256"]:
            raise ValueError("Wrong parent object")

        def chunk(lo: int, hi: int) -> bytes:
            n = f"{prefix}-{lo}-{hi}.bin"
            part = asset(n, url, (lo, hi))
            if a.records[n]["last_modified"] != meta["modified"]:
                raise ValueError("Current field vintage changed during range retrieval")
            return part.read_bytes()

        return meta, chunk

    shn_meta, read_chart = ranged("shn", "https://www.hidro.gov.ar/ArchivosUP/GLACIO/Carta_Tempanos_Sigrid-3.zip")
    chart = chart_sites(shn_meta, read_chart)
    scenes, indices = [], []
    for split, stamp in old["issues"].items():
        issue = datetime.fromisoformat(stamp)
        pts = development_current_points(PACK, issue, old["bounds_m"])
        for berg, (x, y) in pts.items():
            p = asset(f"{split}-{berg}.json", scene_url(x, y, issue))
            scenes.append({"split": split, "berg": berg, "query_point": [x, y],
                           **scene_check(json.loads(p.read_text()), issue, cfg["leads_hours"])})
        prefix = f"rtofs/rtofs.{issue:%Y%m%d}."
        path = asset(split+"-kerchunk.xml", KERCHUNK+"?"+urlencode({"list-type": 2, "prefix": prefix}))
        xml = ElementTree.parse(path)
        if xml.findtext("{*}IsTruncated") != "false" or xml.findtext("{*}Prefix") != prefix:
            raise ValueError("Incomplete RTOFS index inventory")
        keys = [str(x.text) for x in xml.findall(".//{*}Key")]
        for h in cfg["leads_hours"]:
            matched = [k for k in keys if f"_f{issue.hour+h:03}_" in k]
            indices.append({"split": split, "lead_h": h, "matching_keys": matched,
                            "global_prog": [k for k in matched if "_2ds_" in k and "_prog." in k]})

    bulletins = [broadcast(asset("warning-"+n+".html", f"https://www.sealagom.com/coastal/14/message/{v}/"), n)
                 for n, v in MIRRORS.items()]
    issue = datetime.fromisoformat(cfg["development_issue"])
    cycle = issue.replace(hour=cfg["cycle_hour_utc"])
    points = development_current_points(PACK, datetime.fromisoformat(old["issues"]["development"]), old["bounds_m"])
    patches = []
    for h in cfg["leads_hours"]:
        target = issue + timedelta(hours=h)
        fhr = (target - cycle) // timedelta(hours=1)
        url = f"{NOMADS}/rtofs.{cycle:%Y%m%d}/rtofs_glo_2ds_f{fhr:03}_prog.nc"
        meta, chunk = ranged(f"f{fhr:03}", url)
        modified = parsedate_to_datetime(meta["modified"])
        with h5py.File(RangeReader(meta["size"], chunk)) as dataset:
            patch = native_patch(dataset, points, target)
        patches.append({"nominal_lead_h": h, "cycle": cycle.isoformat(), "model_lead_h": fhr,
                        "target": target.isoformat(), "modified": modified.isoformat(),
                        "issue_clock_eligible": forecast_clock_ok(cycle, modified, target, issue, h), **patch})
    verify_manifest(root)
    result = {"config_sha256": sha256(ROOT / "configs/c1_source_followup.json"),
              "manifest_sha256": sha256(a.manifest), "scene_census": scenes, "kerchunk": indices,
              "warnings": bulletins, "official_iceberg_chart": chart, "development_issue": cfg["development_issue"],
              "reserved_issue": cfg["reserved_issue"], "fixed_sites": points, "current_patches": patches}
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, result)
    print(len(scenes), "scene queries;", sum(p["issue_clock_eligible"] for p in patches), "issue-valid current fields")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquire", action="store_true")
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    run(args.source, args.output, args.acquire)
