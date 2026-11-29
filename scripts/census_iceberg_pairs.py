"""Regional census of archived iceberg positions and nominal lead pairs."""
import argparse
import csv
import gzip
import io
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urljoin
from zipfile import ZipFile

from pyproj import Transformer

from polaris.data import ROOT, config, sha256, write_json
from scripts.acquire_c1 import PACK, USNIC, Archive
from scripts.verify_c1_acquisition import verify_manifest

SRC = ROOT / "data/acquisition/berg_census"
OUT = ROOT / "data/evaluation/scientific_validation/berg_census"
BOUNDS = config("c1_acquisition")["bounds_m"]
PROJECT = Transformer.from_crs(4326, 3031, always_xy=True)
CORRIDORS = json.loads((ROOT/"data/evaluation/phase2/archived-midnight/nrt_route_metrics.json").read_text())["corridors"]


def acquire():
    archive = Archive(SRC)
    for key, url in {"byu.html": "https://www.scp.byu.edu/data/iceberg/database1.html",
                     "usap.html": "https://www.usap-dc.org/view/dataset/609350",
                     "usnic.html": USNIC+"/Products/Antarcicebergs"}.items():
        archive.fetch(key, url)
    archive.fetch("consolplot.m", "https://www.scp.byu.edu/data/iceberg/consolplot.m")
    query = urlencode(dict(searchText="IcebergProducts", searchProduct="Antarctic Icebergs CSV",
                           startDate="08/18/2026", endDate="11/29/2026"))
    index = archive.fetch("bulletins.html", USNIC+"/Products/DisplaySearchResults?"+query)
    links = re.findall(r'href="(/File/DownloadArchive\?prd=\d+)"[^>]*>(AntarcticIcebergs_\d{8}\.csv)<', index.read_text())
    if not links:
        raise ValueError("No dated bulletins returned")
    for href, name in sorted(set(links)):
        archive.fetch(name, urljoin(USNIC, href))


def location(lon, lat):
    if not (-180 <= lon <= 180 and -90 <= lat < 0):
        return None
    x, y = PROJECT.transform(lon, lat)
    if not (BOUNDS[0] <= x <= BOUNDS[2] and BOUNDS[1] <= y <= BOUNDS[3]):
        return None
    corridors = []
    for name, c in CORRIDORS.items():
        ay, ax = c["start"]
        by, bx = c["goal"]
        dx, dy = bx-ax, by-ay
        px, py = (x-BOUNDS[0])/25000-ax, (y-BOUNDS[1])/25000-ay
        t = max(0, min(1, (px*dx+py*dy)/(dx*dx+dy*dy)))
        if (px-t*dx)**2+(py-t*dy)**2 <= 0.5**2:
            corridors.append(name)
    return "|".join(corridors)


def records():
    with ZipFile(PACK/"byu-v8.zip") as z:
        for member in sorted(n for n in z.namelist() if n.endswith(".csv")):
            with z.open(member) as f:
                reader = csv.DictReader(io.TextIOWrapper(f))
                sensors = [k[:-2] for k in reader.fieldnames or [] if k.endswith("_3")]
                for row in reader:
                    for s in sensors:
                        if not all(row[s+"_"+k] for k in ("1","2","3")):
                            continue
                        lon, lat, flag = float(row[s+"_2"]), float(row[s+"_1"]), float(row[s+"_3"])
                        corridor = location(lon, lat)
                        if corridor is not None:
                            day = datetime.strptime(row["date"], "%Y%j").date()
                            yield Path(member).stem.upper(), day, member, s, flag, lat, lon, corridor
    for p in sorted(SRC.glob("AntarcticIcebergs_*.csv")):
        with p.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                lon, lat = float(row["Longitude"]), float(row["Latitude"])
                corridor = location(lon, lat)
                if corridor is not None:
                    yield (row["Iceberg"].strip().upper(), datetime.strptime(row["Last Update"], "%m/%d/%Y").date(),
                           p.name, "USNIC_bulletin", None, lat, lon, corridor)


def write_table(path, header, rows):
    with path.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
        with io.TextIOWrapper(gz, newline="") as out:
            writer = csv.writer(out)
            writer.writerow(header)
            writer.writerows(rows)


def timing(original: bool, start: datetime | None, end: datetime | None,
           released: datetime | None, hours: int) -> tuple[bool, bool]:
    if any(t is not None and t.utcoffset() is None for t in (start, end, released)):
        raise ValueError("Timezone required")
    matched = original and start is not None and end is not None and end-start == timedelta(hours=hours)
    return matched, matched and released is not None and start is not None and released <= start


def disjoint(pairs):
    """Maximum count of non-overlapping closed intervals within each archive ID."""
    last: dict[str, date] = {}
    count = 0
    for berg, a, b in sorted(pairs, key=lambda p: (p[0], p[2], p[1])):
        if berg not in last or a > last[berg]:
            count += 1
            last[berg] = b
    return count


def run(out):
    verify_manifest(SRC)
    baseline = json.loads((PACK/"manifest.json").read_text())["byu-v8.zip"]
    if sha256(PACK/"byu-v8.zip") != baseline["sha256"]:
        raise ValueError("Changed BYU vintage")
    obs = sorted(records())
    out.mkdir(parents=True, exist_ok=True)
    write_table(out/"positions.csv.gz", ["berg","day","source_member","sensor","flag","lat","lon","corridors"], obs)
    days = defaultdict(list)
    for i, r in enumerate(obs, 1):
        days[r[:2]].append(i)
    pairs = []
    measured = defaultdict(list)
    counts: Counter = Counter()
    for (berg, day), left in sorted(days.items()):
        for h in (24,48,72):
            end = day+timedelta(hours=h)
            right = days.get((berg,end))
            if right:
                def original(indices):
                    return any(obs[i-1][4] == 1 or obs[i-1][3] == "USNIC_bulletin" for i in indices)
                ok = original(left) and original(right)
                # Both adapters expose calendar dates only. The origin clock and release remain unknown.
                retrospective, strict = timing(ok, None, None, None, h)
                counts[h, "exact"] += retrospective
                counts[h, "strict"] += strict
                if ok:
                    lcor, rcor = [{c for i in group if original([i]) for c in obs[i-1][7].split("|") if c}
                                  for group in (left, right)]
                    counts[h, "corridor"] += bool(lcor & rcor)
                    counts[h, "post_catalog"] += end > date(2025, 4, 22)
                    measured[h].append((berg,day,end))
                pairs.append((berg,day,end,h,"|".join(map(str,left)),"|".join(map(str,right)),int(ok),
                              int(retrospective),int(strict),"DAY_PRECISION|PER_FIX_RELEASE_UNKNOWN"+("" if ok else "|NO_ORIGINAL_AT_BOTH_ENDS")))
    write_table(out/"pairs.csv.gz", ["berg","start","end","nominal_hours","start_position_rows","end_position_rows",
                                     "original_both_days","exact_retrospective","strict_replay","reason"], pairs)
    all_pairs = [p for rows in measured.values() for p in rows]
    report = {"inputs": {"byu": baseline,"bulletin_manifest_sha256":sha256(SRC/"manifest.json")},
              "positions":len(obs),"candidates":len(pairs),"original_pairs":len(all_pairs),
              "original_by_nominal_lead":{h:len(measured[h]) for h in (24,48,72)},
              "disjoint_by_nominal_lead":{h:disjoint(measured[h]) for h in (24,48,72)},
              "disjoint_pooled":disjoint(all_pairs),"ids_with_original_pairs":len({p[0] for p in all_pairs}),
              "period":[min(p[1] for p in all_pairs).isoformat(),max(p[2] for p in all_pairs).isoformat()],
              "exact_retrospective_by_lead":{h:counts[h,"exact"] for h in (24,48,72)},
              "strict_by_lead":{h:counts[h,"strict"] for h in (24,48,72)},
              "same_corridor_original_pairs":{h:counts[h,"corridor"] for h in (24,48,72)},
              "original_pairs_after_advertised_end":{h:counts[h,"post_catalog"] for h in (24,48,72)},
              "position_flag_counts":dict(Counter(str(r[4]) for r in obs))}
    write_json(out/"summary.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquire", action="store_true")
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    if args.acquire:
        acquire()
    print(run(args.output)["original_by_nominal_lead"])
