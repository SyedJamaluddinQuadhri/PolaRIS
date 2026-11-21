import argparse
from pathlib import Path

from polaris.public_forcing import retrieve_public

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract the regional ERA5 and GLORYS12V1 prescribed hindcast.")
    parser.add_argument("--output", type=Path, default=Path("data/archive/prescribed_forcing.nc"))
    options = parser.parse_args()
    manifest = retrieve_public(options.output)
    print(manifest["time_steps"], manifest["valid_start"], manifest["valid_end"], manifest["fields"])
