import argparse
from pathlib import Path

from polaris.forcing import align_reanalysis

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Project supplied ERA5 and GLORYS subsets for prescribed hindcast.")
    parser.add_argument("--era5", type=Path, required=True)
    parser.add_argument("--glorys", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/archive/prescribed_forcing.nc"))
    args = parser.parse_args()
    manifest = align_reanalysis(args.era5, args.glorys, args.output)
    print(f"{args.output} ({manifest['mode']})")
