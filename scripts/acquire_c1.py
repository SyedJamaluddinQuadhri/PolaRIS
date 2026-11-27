"""Acquire the frozen two-issue Weddell evidence pack. Preserve original response bytes."""

import argparse
import csv
import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from pyproj import Transformer

from polaris.data import NSIDC, ROOT, config, sha256, write_json
from polaris.issued_sic import MASK_NAME, NRT
from scripts.audit_operational_archive import GFS, RTOFS, USNIC
from scripts.c1_native_current import sample_native_current
from scripts.probe_issued_forcing import get_messages

PACK = ROOT / "data/acquisition/c1_v1"
CAT = "https://stac.marine.copernicus.eu/metadata/GLOBAL_ANALYSISFORECAST_PHY_001_024/"
CURRENT = "cmems_mod_glo_phy-cur_anfc_0.083deg_PT6H-i_202406"


class Archive:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.manifest = root / "manifest.json"
        self.records = json.loads(self.manifest.read_text()) if self.manifest.exists() else {}

    def fetch(self, name: str, url: str, interval: tuple[int, int] | None = None,
              *, head: bool = False, etag: str | None = None) -> Path:
        path = self.root / name
        method = "HEAD" if head else "GET"
        bounds = list(interval) if interval else None
        if name in self.records:
            rec = self.records[name]
            if ((rec["url"], rec["method"], rec["range"]) != (url, method, bounds)
                    or (etag is not None and rec["etag"] != etag) or sha256(path) != rec["sha256"]):
                raise ValueError(f"Conflicting frozen asset {name}")
            return path
        headers = {"User-Agent": "PolaRIS scientific archive census"}
        if etag:
            headers["If-Match"] = etag
        if interval:
            headers["Range"] = f"bytes={interval[0]}-{interval[1]}"
        with urlopen(Request(url, headers=headers, method=method), timeout=35) as response:
            if interval and (response.status != 206 or not response.headers.get("Content-Range", "").startswith(
                    f"bytes {interval[0]}-{interval[1]}/")):
                raise ValueError(f"Range not honored: {url}")
            if etag and response.headers.get("ETag") != etag:
                raise ValueError("Native object ETag changed")
            http = dict(response.headers.items())
            body = json.dumps(http, indent=2).encode() if head else response.read(9_000_001)
            if len(body) > 9_000_000 or (interval and len(body) != interval[1] - interval[0] + 1):
                raise ValueError(f"Invalid response size for {name}")
            rec = {"url": url, "method": method, "range": bounds, "http_status": response.status,
                   "last_modified": response.headers.get("Last-Modified"), "etag": response.headers.get("ETag"),
                   "retrieved_at": datetime.now(UTC).isoformat(), "bytes": len(body),
                   "sha256": hashlib.sha256(body).hexdigest()}
        path.write_bytes(body)
        self.records[name] = rec
        tmp = self.manifest.with_suffix(".tmp")
        write_json(tmp, self.records)
        tmp.replace(self.manifest)
        return path


def development_current_points(root: Path, issue: datetime, bounds: list[int]) -> dict[str, tuple[float, float]]:
    # Select the positions in the last dated regional bulletin preceding the development clock.
    files = sorted(p for p in root.glob("AntarcticIcebergs_*.csv") if
                   datetime.strptime(p.stem.split("_")[1], "%Y%m%d").date() < issue.date())
    project = Transformer.from_crs(4326, 3031, always_xy=True)
    points = {}
    with files[-1].open(encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            lon, lat = float(row["Longitude"]), float(row["Latitude"])
            x, y = project.transform(lon, lat)
            if bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                points[row["Iceberg"]] = (lon, lat)
    return points


def acquire(root: Path) -> None:
    cfg = config("c1_acquisition")
    out = Archive(root)
    start, end = (date.fromisoformat(d).strftime("%m/%d/%Y") for d in cfg["snapshot_window"])
    for kind in ("CSV", "Shapefile", "PDF"):
        query = urlencode(dict(searchText="IcebergProducts", searchProduct="Antarctic Icebergs " + kind,
                               startDate=start, endDate=end))
        index = out.fetch(f"usnic-{kind}.html", f"{USNIC}/Products/DisplaySearchResults?{query}")
        links = re.findall(r'href="(/File/DownloadArchive\?prd=\d+)"[^>]*>(AntarcticIcebergs_\d{8}\.\w+)<',
                           index.read_text())
        if not links:
            raise ValueError(f"No USNIC {kind} records returned")
        for href, name in sorted(set(links)):
            out.fetch(name, urljoin(USNIC, href))
    out.fetch("byu-catalog.html", "https://www.scp.byu.edu/data/iceberg/database1.html")
    out.fetch("byu-latest.html", "https://www.scp.byu.edu/current_icebergs.html")
    # Retain the atomic consolidated archive as the source for the original-flag census.
    byu = out.fetch("byu-v8.zip", "https://www.scp.byu.edu/data/iceberg/consolidated_database_v8.0.zip")
    if sha256(byu) != "47d899c8bb1c3266d0b8c94a6f87c435dc68827a53f39dea3d78fe68ccc40cae":
        raise ValueError("Unexpected BYU v8 vintage")
    item = out.fetch("copernicus-current.json", CAT + CURRENT + "/dataset.stac.json")
    native = json.loads(item.read_text())["assets"]["native"]["href"]
    bucket, prefix = native.split("/native/")
    out.fetch("surface-mask.nc", NSIDC + "ancillary/" + MASK_NAME)
    for split, stamp in cfg["issues"].items():
        issue = datetime.fromisoformat(stamp)
        cycle = issue.replace(hour=0)
        base = f"{RTOFS}/rtofs.{cycle:%Y%m%d}/rtofs_glo.t00z."
        for h in cfg["leads_hours"]:
            target = issue + timedelta(hours=h)
            fhr = int((target - cycle).total_seconds() // 3600)
            key = f"{split}-{h}"
            lookup = "native/" + prefix + target.strftime("/%Y/%m/glo12_rg_6h-i_%Y%m%d-%Hh_")
            xml = out.fetch(key+"-cop.xml", bucket+"/?"+urlencode({"list-type": 2, "prefix": lookup}))
            if ElementTree.parse(xml).findtext("{*}IsTruncated") != "false":
                raise ValueError("Incomplete Copernicus valid-time listing")
            if split == "development" and h == min(cfg["leads_hours"]):
                item_node, = ElementTree.parse(xml).findall("{*}Contents")
                url = bucket + "/" + str(item_node.findtext("{*}Key"))
                tag = str(item_node.findtext("{*}ETag"))
                size = int(str(item_node.findtext("{*}Size")))

                def read_chunk(first: int, last: int) -> bytes:
                    return out.fetch(f"{key}-cop-{first}-{last}.bin", url, (first, last), etag=tag).read_bytes()

                sample_native_current(size, read_chunk, development_current_points(root, issue, cfg["bounds_m"]), target)
            out.fetch(key+"-surface.b", base + f"f{fhr:02}.archs.b")
            out.fetch(key+"-surface-head.json", base + f"f{fhr:02}.archs.a.tgz", head=True)
            grib = f"{GFS}/gfs.{cycle:%Y%m%d}/00/atmos/gfs.t00z.pgrb2.0p25.f{fhr:03}"
            idx = out.fetch(key+"-wind.idx", grib+".idx")
            for var, interval in get_messages(idx.read_text(), fhr).items():
                out.fetch(key+"-"+var+".grib2", grib, interval)
        # Cover the full 120 h freshness window plus a prior day to diagnose staleness.
        for offset in sorted({*range(-6, 1), *(h // 24 for h in cfg["leads_hours"])}):
            day = issue.date() + timedelta(days=offset)
            name = f"sic_pss25_{day:%Y%m%d}_am2_icdr_v04r00.nc"
            out.fetch(name, f"{NRT}south/daily/{day.year}/{name}")
    print(len(out.records), "original assets and HTTP evidence records")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=PACK)
    acquire(parser.parse_args().output)
