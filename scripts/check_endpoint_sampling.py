"""Compare development-grid SIC with direct native sampling at identical reported positions."""

import json
from datetime import date

import numpy as np
import xarray as xr

from polaris.data import ROOT, sic_arrays, write_json
from scripts.acquire_c1 import PACK
from scripts.match_environment import ARCH, OUT, PROJECT, checked, clean_sic


def run():
    coverage = json.loads((OUT/"coverage.json").read_text())
    archive = {r["filename"]:r for r in json.loads((ARCH/"source_manifest.json").read_text())["sources"]}
    mask_path = PACK/"surface-mask.nc"
    checked(mask_path,json.loads((PACK/"manifest.json").read_text())[mask_path.name]["sha256"])
    comparisons = {}
    with xr.open_dataset(mask_path,engine="h5netcdf",mask_and_scale=False) as mask:
        for filename in sorted({r["sic_source"] for r in coverage.values()}):
            path = ROOT/"data/raw"/filename
            if not path.exists():
                from polaris.data import fetch
                path.parent.mkdir(parents=True,exist_ok=True)
                record = archive[filename]
                fetch(record["url"],path,record["product"],record["version"])
            checked(path,archive[filename]["sha256"])
            with xr.open_dataset(path,engine="h5netcdf",mask_and_scale=False) as source:
                if not all(np.array_equal(mask[k], source[k]) for k in ("x","y")):
                    raise ValueError("Unexpected ancillary grid")
            rows = [(i,r) for i,r in coverage.items() if r["sic_source"]==filename]
            xs,ys = PROJECT.transform([float(r["lon"]) for _,r in rows],[float(r["lat"]) for _,r in rows])
            v,q,t,_,index = sic_arrays(path,np.asarray(xs),np.asarray(ys),date.fromisoformat(rows[0][1]["day"]))
            water = mask.surface_type.values[index] == 50
            for n,(i,r) in enumerate(rows):
                native = clean_sic(v[n,n],int(q[n,n]),int(t[n,n]),water[n,n])
                comparisons[i] = {"regional":r["sic"],"native":native,"native_qa":int(q[n,n]),
                                  "native_cell_yx":[int(a[n,n]) for a in index]}
    deltas = [abs(r["native"]-r["regional"]) for r in comparisons.values()
              if r["native"] is not None and r["regional"] is not None]
    summary = {"positions":len(comparisons),"jointly_supported":len(deltas),
               "different_by_over_half_percentage_point":sum(d>0.005 for d in deltas),
               "maximum_absolute_fraction_difference":max(deltas,default=None),"rows":comparisons}
    write_json(OUT/"native_sensitivity.json",summary)
    print({k:v for k,v in summary.items() if k!="rows"})


if __name__ == "__main__":
    run()
