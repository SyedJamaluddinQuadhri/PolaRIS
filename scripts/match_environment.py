"""Offline date-based development colocation, with a bounded as-issued GFS source probe."""

import argparse
import csv
import gzip
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import xarray as xr
from pyproj import Transformer

from polaris.data import ROOT, sha256, write_json
from scripts.acquire_c1 import Archive
from scripts.audit_operational_archive import GFS
from scripts.census_iceberg_pairs import CORRIDORS
from scripts.probe_issued_forcing import get_messages
from scripts.verify_c1_acquisition import verify_manifest, wind

ARCH = ROOT/"data/archive"
PHASE1 = ROOT/"data/evaluation/scientific_validation/berg_census"
OUT = ROOT/"data/evaluation/scientific_validation/environmental_matching"
RAW = ROOT/"data/acquisition/environmental_matching"
PROJECT = Transformer.from_crs(4326, 3031, always_xy=True)


def checked(path: Path, digest: str):
    if sha256(path) != digest:
        raise ValueError(f"Source checksum mismatch: {path.name}")


def clean_sic(value, qa, temporal, water):
    if (not water or qa == 255 or qa & (1 | 2 | 4 | 8 | 16 | 32 | 64)
            or temporal != 0 or not np.isfinite(value) or not 0 <= value <= 1):
        return None
    return float(value)


def vector(east, north, units):
    if units != ("m/s", "m/s"):
        raise ValueError("Expected east/north velocity in metres per second")
    return [float(east), float(north)] if np.isfinite([east, north]).all() else None


def selection():
    split = json.loads((ARCH/"split_manifest.json").read_text())["train"]
    with gzip.open(PHASE1/"pairs.csv.gz", "rt") as f:
        pairs = [r for r in csv.DictReader(f) if r["original_both_days"] == "1"
                 and r["start"] in split["issue_dates"] and r["end"] <= split["target_end"]]
    required = {int(n) for p in pairs for k in ("start_position_rows","end_position_rows") for n in p[k].split("|")}
    with gzip.open(PHASE1/"positions.csv.gz","rt") as f:
        positions = {i: r for i,r in enumerate(csv.DictReader(f),1) if i in required
                     and (r["flag"] == "1.0" or r["sensor"] == "USNIC_bulletin")}
    return pairs, positions


def gfs_probe(pairs, positions, acquire):
    p = min(pairs, key=lambda r: (r["start"], r["end"], r["berg"]))
    clock = datetime.fromisoformat(p["start"]).replace(tzinfo=UTC)
    lead = int(p["nominal_hours"])
    url = f"{GFS}/gfs.{clock:%Y%m%d}/00/atmos/gfs.t00z.pgrb2.1p00.f{lead:03}"
    arc = Archive(RAW)
    if acquire:
        index = arc.fetch("pilot-wind.idx",url+".idx")
        for var, interval in get_messages(index.read_text(),lead).items():
            arc.fetch(f"pilot-{var}.grib2",url,interval)
    rec = verify_manifest(RAW)
    points = [positions[int(i)] for i in p["end_position_rows"].split("|") if int(i) in positions]
    locations = [(r["berg"],float(r["lon"]),float(r["lat"])) for r in points]
    with xr.open_dataset(ARCH/"feature_cube.nc",engine="h5netcdf") as grid:
        for name, corridor in CORRIDORS.items():
            for endpoint in ("start","goal"):
                y,x = corridor[endpoint]
                locations.append((name+" "+endpoint,float(grid.longitude[y,x]),float(grid.latitude[y,x])))
    coords = "".join(f"{lon} {lat}\n" for _,lon,lat in locations)
    info, _ = wind(RAW,rec,"pilot",clock,lead,coords,(len(locations),))
    uv = [subprocess.check_output(["gdallocationinfo","-wgs84","-valonly",str(RAW/f"pilot-{v}.grib2")],
                                  input=coords,text=True).split() for v in ("UGRD","VGRD")]
    samples = [{"name":name,"lon":lon,"lat":lat,"uv_m_s":vector(float(u),float(v),("m/s","m/s"))}
               for (name,lon,lat),u,v in zip(locations,*uv,strict=True)]
    return {"berg":p["berg"],"samples":samples,"forecast":info,
            "clock_role":"native model cycle only; iceberg issue time unknown"}


def run(out: Path, acquire=False):
    pairs, positions = selection()
    if len({(p["berg"],p["start"],p["end"]) for p in pairs}) != len(pairs):
        raise ValueError("Duplicate candidate pairs")
    inventory = json.loads((ARCH/"source_manifest.json").read_text())
    provenance = json.loads((ARCH/"prescribed_forcing.manifest.json").read_text())
    for name in ("feature_cube.nc","split_manifest.json"):
        checked(ARCH/name, inventory["products"][name])
    checked(ARCH/"prescribed_forcing.nc", provenance["sha256"])
    raw = {r["valid_date"]:r for r in inventory["sources"] if "valid_date" in r}
    probe = gfs_probe(pairs,positions,acquire)
    coverage = {}
    days = sorted({r["day"] for r in positions.values()})
    for day in days:
        # The verified regional cube is sufficient for offline replay on fresh checkouts.
        path = ROOT/"data/raw"/raw[day]["filename"]
        if path.exists():
            checked(path,raw[day]["sha256"])
    depth = provenance["provider_attributes"]["GLORYS12V1"]["z_min"]
    if not np.isclose(depth,0.494025) or provenance["mode"] != "prescribed-forcing":
        raise ValueError("Unexpected forcing depth or provenance")
    with xr.open_dataset(ARCH/"feature_cube.nc",engine="h5netcdf") as ice, xr.open_dataset(
            ARCH/"prescribed_forcing.nc",engine="h5netcdf") as fields:
        if any(not np.array_equal(ice[k],fields[k]) for k in ("x","y","time")) or any(
                d.attrs.get("crs") != "EPSG:3031" for d in (ice,fields)):
            raise ValueError("Regional grids or UTC date labels disagree")
        for i,r in positions.items():
            x,y = PROJECT.transform(float(r["lon"]),float(r["lat"]))
            ix,iy = int(np.argmin(abs(ice.x.values-x))),int(np.argmin(abs(ice.y.values-y)))
            if max(abs(ice.x.values[ix]-x),abs(ice.y.values[iy]-y)) > 12500:
                raise ValueError("Outside regional grid")
            cell = dict(y=iy,x=ix)
            a = ice.sel(time=r["day"]).isel(cell)
            b = fields.sel(time=r["day"]).isel(cell)
            qa,temporal,surface = (int(a[k].item()) for k in ("sic_qa","sic_temporal_interpolation","surface_type"))
            def read_pair(prefix):
                east,north = (b[prefix+k] for k in ("_east","_north"))
                return vector(east.item(),north.item(),(east.units,north.units))
            coverage[i] = {**r,"observed_at":None,"grid_yx":[iy,ix],"surface_code":surface,"qa":qa,
                           "temporal_flag":temporal,"weather_filtered":bool(qa & 3),"sic_source":raw[r["day"]]["filename"],
                           "sic":clean_sic(a.feature_cube.sel(feature="sic").item(),qa,temporal,surface==50),
                           "wind":read_pair("wind"),"current":read_pair("current"),
                           "forcing_label_utc":r["day"]+"T00:00:00Z","wind_cycle":None,"current_cycle":None,
                           "forcing_available_at":None,"current_depth_m":depth}
    ledger = []
    for p in pairs:
        refs = [[int(n) for n in p[k].split("|") if int(n) in coverage] for k in ("start_position_rows","end_position_rows")]
        if not all(refs):
            raise ValueError("Original endpoint missing")
        supported = {v:all(coverage[i][v] is not None for group in refs for i in group) for v in ("sic","wind","current")}
        reasons = ["UNKNOWN_OBSERVATION_HOURS","UNKNOWN_ORIGIN_RELEASE","PRESCRIBED_FORCING"]
        reasons.extend("UNSUPPORTED_"+v.upper() for v,ok in supported.items() if not ok)
        ledger.append({"berg":p["berg"],"start_day":p["start"],"end_day":p["end"],"issue_at":None,
                       "target_at":None,"nominal_hours":int(p["nominal_hours"]),"start_refs":refs[0],"end_refs":refs[1],
                       **supported,"strict":bool(int(p["strict_replay"])) and provenance["mode"] != "prescribed-forcing",
                       "exact_retrospective":bool(int(p["exact_retrospective"])) and all(supported.values()),"reasons":reasons})
    counts = {v:sum(r[v] for r in ledger) for v in ("sic","wind","current","strict","exact_retrospective")}
    counts.update(all_three=sum(all(r[k] for k in ("sic","wind","current")) for r in ledger),
                  pairs=len(ledger),ids=len({r["berg"] for r in ledger}),days=days)
    out.mkdir(parents=True,exist_ok=True)
    write_json(out/"manifest.json",{"source_files":{p.name:sha256(p) for p in [
        ARCH/"source_manifest.json",ARCH/"prescribed_forcing.manifest.json",ARCH/"feature_cube.nc",
        ARCH/"prescribed_forcing.nc",RAW/"manifest.json",PHASE1/"positions.csv.gz",PHASE1/"pairs.csv.gz",
        ROOT/"configs/environmental_matching.json",ARCH/"split_manifest.json"]},
        "scope":{"base_ledger":"data/evaluation/scientific_validation/berg_census/pairs.csv.gz",
                 "override_key":["berg","start_day","end_day"],
                 "outside_development_environmental_coverage":"not_assessed",
                 "decision_time":None,"observation_hours":None},
        "products":{"sic":{"product":"G02202 v6 F17","units":"fraction","grid":"EPSG:3412, 25 km",
                           "license":"No constraints on data access or use (native attribute)"},
                    "wind":{"product":"ARCO ERA5 hourly 10 m wind v3","units":"m/s","cycle":None,
                            "licence_url":"https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels"},
                    "current":{"product":"GLOBAL_MULTIYEAR_PHY_001_030 GLORYS12V1","units":"m/s","cycle":None,
                               "depth_m":depth,"licence_url":"https://marine.copernicus.eu/user-corner/service-commitments-and-licence"},
                    "gfs":{"product":"NOAA operational GFS 1 degree GRIB2","units":"m/s",
                           "license":"US federal model output; no product-specific license in the GRIB messages"}},
        "daily_sic_sources":[raw[d] for d in days],"gfs_probe":probe,
        "forcing_chunk_manifest":"data/archive/prescribed_forcing.manifest.json"})
    write_json(out/"coverage.json",coverage)
    write_json(out/"cases.json",ledger)
    write_json(out/"counts.json",counts)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=OUT)
    parser.add_argument("--acquire",action="store_true")
    args = parser.parse_args()
    print(run(args.output,args.acquire))
