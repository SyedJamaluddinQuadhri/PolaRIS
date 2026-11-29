# Environmental matching of development-period iceberg positions

**96 dated pairs had valid endpoint sea ice, wind and near-surface currents. Zero qualified for exact-hour retrospective verification or strict historical replay.** The missing observation hours prevent construction of a timed origin and verification target. Environmental availability alone cannot support a historical comparison of coupled and independently paired routes.

## Selection and counting

The Phase 1 ledger contains 116,720 original-position date pairs from 162 archive IDs. Design checkpoint `d44eb6f` selected every pair whose origin belongs to the existing 2023 training issue dates and whose end lies inside the training target period. It preceded environmental sampling. All original sensor alternatives had to be supported at both endpoints. This produced 32 pairs at each nominal 1-, 2- and 3-day separation. Other Phase 1 cases retain their original exclusion reasons and have unassessed environmental coverage. The December 3 reservation and historical test split were never scored. [Selection](../configs/environmental_matching.json) · [Case ledger](../data/evaluation/scientific_validation/environmental_matching/cases.json)

| Measure | Development result |
|---|---:|
| Pairs screened | 96 |
| Unfiltered daily SIC at both endpoints | 96 |
| Both ERA5 10 m wind components at both endpoints | 96 |
| Both GLORYS near-surface current components at both endpoints | 96 |
| All three products at both endpoints | 96 |
| Fully matched exact 24/48/72 h retrospective cases | 0 / 0 / 0 |
| Fully matched strict 24/48/72 h replay cases | 0 / 0 / 0 |

The 96 pairs link to 80 original position records on 23 calendar dates from 1 August to 3 September 2023, with 21 distinct origin dates. Seven IDs contributed: A23A, A74B, A76B, A76C, A80A, A80D, D20A. At most 33 pairs have disjoint closed date intervals within each ID when all leads are pooled. This is one development period. Statistical independence between storms, bergs and trajectories is unestablished. [Counts](../data/evaluation/scientific_validation/environmental_matching/counts.json)

## Field definitions and evidence

| Product | Quantity and clock | Evidence and limitations |
|---|---|---|
| NOAA/NSIDC G02202 v6 F17 | Southern daily composite, 25 km EPSG:3412. Concentration fraction after native scale 0.01. | Verified selected daily raw files against the original source manifest and verified the regional cube. Preserved native surface codes, QA byte, temporal flag and a weather-filter indicator. Weather filtering, land/lake/coast, spillover, invalid ice mask, interpolation and missing input all yield unavailable SIC in this study. An unflagged water zero remains valid. Product creation and retained HTTP modification dates postdate the study. Native license says “No constraints on data access or use”. |
| ERA5 hourly, ARCO v3 | 10 m eastward/northward wind in m/s sampled at the archive's 00:00 UTC field time on each date. | Prescribed reanalysis; original issue cycle and original availability are unknown. The daily track has no acquisition hour. Contains modified Copernicus Climate Change Service information. See the CDS dataset licence. |
| GLORYS12V1, GLOBAL_MULTIYEAR_PHY_001_030 | Daily mean eastward/northward currents, m/s, shallowest supported model level approximately 0.494 m. | The existing reader selects the nearest-to-surface native elevation and rejects unsupported depths. Date labels represent the daily product. Original delivery time is unverified. Contains modified Copernicus Marine Service information. Public STAC and public range/chunk access worked for the retained subset; no authentication was needed. |
| NOAA GFS | Supplemental operational 1° forecast, 10 m wind, 1 August 00 UTC cycle, valid 4 August 00 UTC (72 h). | First candidate in date/end/ID order, A23A. Retrieved the inventory and both original GRIB messages by byte range. Decoded units, level and both clocks. Both components were finite at the reported target and all six fixed corridor endpoints. Retained objects have modification time 03:50:52 UTC, after cycle initialization. No historical iceberg decision clock is known. The pilot does not supply winds for all 96 cases. U.S. federal model output; no separate licence field was verified in the messages. |
| NOAA RTOFS | Availability check at the same cycle and model lead as the GFS pilot. | Three candidate native surface-header, surface prognostic NetCDF and diagnostic NetCDF keys returned HTTP 404. This check is scoped to those objects. No depth-averaged velocity was substituted. |

[Source manifest, daily SIC URLs, hashes and releases](../data/evaluation/scientific_validation/environmental_matching/manifest.json) · [Original ERA5 and GLORYS chunk records](../data/archive/prescribed_forcing.manifest.json) · [Original GFS range manifest](../data/acquisition/environmental_matching/manifest.json) · [RTOFS request log](../data/evaluation/scientific_validation/environmental_matching/rtofs_inventory.json) · [NSIDC](https://nsidc.org/data/g02202) · [ERA5 and terms](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels) · [Copernicus Marine licence](https://marine.copernicus.eu/user-corner/service-commitments-and-licence)

## Matching and independent spatial check

The case entries link to position records by the one-based Phase 1 row ID. Each record retains date, coordinates, source member, sensor, regional grid indices, masks and numerical environmental values. Native geographical vectors remain east/north in m/s. EPSG:3031 is used to find the nearest regional cell within half a grid step per axis. Both vector components must be finite. No time interpolation, future observation reconstruction or displacement estimate was used. Values at two positions cannot establish conditions along a connecting path. [Position and coverage ledger](../data/evaluation/scientific_validation/environmental_matching/coverage.json)

As an independent follow-up, the native SIC reader sampled the same 80 geographic positions directly in EPSG:3412, using the same QA and water rules. All 80 were supported under both sampling paths. **29 differed by more than 0.5 percentage point, with a maximum difference of 18 percentage points.** Regional grid-cell coverage can therefore agree while the concentration used by a drift model differs materially. [Native-cell comparison](../data/evaluation/scientific_validation/environmental_matching/native_sensitivity.json)

## Reproduction and next experiment

Run from the repository root with the project Python environment and GDAL GRIB tools:

```bash
python -m scripts.match_environment --acquire
python -m scripts.match_environment --output /tmp/env-verify
python -m scripts.check_endpoint_sampling
pytest -q
ruff check .
mypy --explicit-package-bases --ignore-missing-imports --check-untyped-defs scripts/match_environment.py scripts/check_endpoint_sampling.py
```

The main command replays offline without the acquisition switch. The sensitivity command can fetch missing native daily SIC files by their recorded URL and checks the archived digest. Acquisition reuses the verified regional products and fetches missing GFS messages only. The project builders for the original regional products are `scripts/build_archive.py` and `scripts/fetch_public_forcing.py`.

For Phase 3, obtain region-matched native scene/fix times, stable IDs, quality flags and first-release records for a separate development trajectory. First verify exact-lead drift endpoints and forcing along the full trajectory. Reserve independent issues before testing route decisions. The current sample supports spatial-sampling sensitivity; it supplies no measured C1 routing benefit.
