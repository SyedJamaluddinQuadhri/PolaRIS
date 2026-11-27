# Historical C1 acquisition and eligibility, November 2026

**Zero historical joint episodes qualified.** Two Weddell Sea issue times, two named icebergs per issue and three leads produced 12 candidate rows from four issue–iceberg combinations. All 12 lacked a release-verified recent track origin, a timed same-ID target and a decoded issue-valid local current vector. Four rows had a position reported on the target calendar day. These observations support the weekly census. They cannot verify a position at 18:00 UTC. [Case ledger](../data/evaluation/scientific_validation/c1_acquisition/ledger.json) · [Field and source evidence](../data/evaluation/scientific_validation/c1_acquisition/eligibility.json)

## Study design

Checkpoint `5838045` froze the Weddell–Antarctic Peninsula region, two dates, all three leads and the independent SIC persistence fallback before scoring. The EPSG:3031 grid has 44 × 32 cell centres at 25 km spacing. Development used 5 November at 18:00 UTC. Reserved evaluation used 12 November at 18:00 UTC. Both follow the preceding study's last verifying date. The target windows were 6–8 and 13–15 November. The issue clock was the first native six-hour clock after the earlier training-selected 14:00 release clock. No fit or selection used either window's scores. The same two bergs appeared in both windows, so the split provides temporal separation only. [Frozen design](../configs/c1_acquisition.json)

## Provider findings

| Source | What the retained records establish | Decision |
|---|---|---|
| USNIC Antarctic iceberg reports | CSVs, PDFs and shapefiles for 30 October, 6 November and 13 November. D33A and D33D each appeared three times in the region. CSV and PDF give a “Last Update” date. The archive lists a file date. The shapefile attribute tables have no observation-clock field. The PDF includes a creation clock. Original public release hour and event hour are unknown. | Four adjacent weekly same-ID pairs and zero pairs at one, two or three days. Even assigning each last pre-issue fix the latest possible time on its reported day gives an age of at least 138 hours at issue. The existing iceberg exclusion threshold is 96 hours. |
| BYU consolidated Antarctic archive and current snapshot | The catalog describes v8 through 22 April 2025 and original/interpolated flags. A full archive scan for 29 October–16 November 2026 found 0 regional original NIC and 0 original ASCAT rows. The separately retained latest-position page uses day-of-year and its retained vintage postdates the study issues. | No matched short-lead case. The dated consolidated archive and mutable snapshot supply no verified issue-time origins for this window. |
| Copernicus Marine global analysis/forecast current product | Native metadata give eastward and northward velocity in m/s, a 1/12° grid reaching 80°S and a shallowest level at 0.494 m. All six complete valid-time prefix listings returned a single `hcst` object. Development objects carry R20261118, reserved objects R20261125. Their archive modification dates are 19 and 26 November respectively. | All six retained vintages postdate issue. A release-day suffix provides no exact forecast cycle hour. The public version-list request for the first target returned HTTP 403. Earlier vintages remain unverified. |
| NOAA RTOFS global HYCOM surface archives | For both 00:00 UTC model cycles, verified headers and matching binary object metadata at forecast hours 42, 66 and 90. Their model-day clocks agree with the three 18:00 UTC targets. Both layer-one velocity components are listed separately from the barotropic components. All six pairs of objects have Last-Modified before the 18:00 issue. | Each native data object is a 437.7–438.3 MB compressed global archive. A 64-byte range probe confirmed gzip on the first object. The corresponding bare `.a` key returned 404. A bounded regional decoding path for these objects was not established. Grid rotation, valid ocean cells and physical velocity reconstruction still need verification. The earlier global diagnostic NetCDF contained only barotropic velocities. |
| NOAA GFS | Byte-range decoded both 10 m wind components from the 00:00 UTC cycle for all six targets. Verified common object and ETag, GRIB level, m/s units, reference time, forecast seconds, valid time and archive modification before issue. | Both components were finite on all 1,408 grid centres for each target. This checks wind availability at the sampled horizons. It does not validate skill or a continuous joint trajectory. |
| NOAA/NSIDC G10016 near-real-time daily SIC | Retained 17 daily netCDFs and the native static surface mask. The reader verifies EPSG:3412, grid alignment, fraction scale, daily coverage and source/quality masks before sampling the frozen EPSG:3031 grid. Input eligibility uses the latest of coverage end, creation and HTTP Last-Modified. | For both issues the input was 114 hours and one second past coverage end. It triggered the existing stale review flag and remained inside the 120-hour exclusion limit. Each had 1,129 supported water cells. |

Original provider URLs, acquisition UTC, object validators when supplied, HTTP method, byte ranges and SHA-256 digests are recorded per asset. Object Last-Modified bounds the retained vintage under the project's archive convention. It does not establish the original public bulletin release or prove uninterrupted service. Serialized HEAD responses contain HTTP headers only. [Source manifest and acquisition log](../data/acquisition/c1_v1/manifest.json) · [Previous operational source check](historical_forecast_contrasts.md#follow-up-on-the-public-forecast-objects)

## Local current decoding check

For the first development target, eight original HTTP ranges totaling 4,259,155 bytes reproduced the Copernicus HDF5 metadata and native current samples offline from a 1.94 GB parent object. Both points were selected from the preceding regional bulletin. Sampling used the shallowest level and nearest native geographic grid point, checked variable names, time, depth, fill values and units, and preserved the parent ETag. The samples describe currents on 6 November at the *old bulletin positions*. They supply no evidence about the contemporaneous iceberg positions.

| Listed iceberg | Sample latitude, longitude | Depth (m) | East (m/s) | North (m/s) |
|---|---|---:|---:|---:|
| D33A | −64.0000°, −55.2500° | 0.494 | 0.16244 | −0.01223 |
| D33D | −63.6667°, −55.2500° | 0.494 | 0.12359 | −0.00780 |

These samples are suitable for a prescribed-forcing diagnostic only. The verifier excludes them from issued forcing. Only the first development horizon was sampled numerically from this later product. Checked samples and clocks are recorded per target. [Numeric evidence](../data/evaluation/scientific_validation/c1_acquisition/eligibility.json)

## Independent SIC validation

The preregistered fallback held the latest available SIC grid fixed at issue and scored all common QA-valid ocean cells against the daily verifying product. Each daily composite includes observations at multiple times. The nominal lead identifies the target day containing issue plus lead. A particular pixel's instantaneous 18:00 concentration is unknown. The reserved input was the 7 November observation, eligible by 12 November; the same day had previously served as development verification. No parameters were fitted. Errors are fractions of sea-ice concentration.

| Split | Lead (h) | Common cells | MAE | RMSE |
|---|---:|---:|---:|---:|
| Development | 24 | 1,129 | 0.03786 | 0.09950 |
| Development | 48 | 1,129 | 0.03955 | 0.08919 |
| Development | 72 | 1,129 | 0.04937 | 0.13399 |
| Reserved | 24 | 1,129 | 0.04636 | 0.12648 |
| Reserved | 48 | 1,129 | 0.03989 | 0.10382 |
| Reserved | 72 | 1,129 | 0.04179 | 0.10719 |

Each split contains one forecast issue. Spatially correlated cells and repeated horizons cannot provide independent episode replication. These are descriptive SIC errors. Route-decision skill, iceberg drift skill and C1 benefit remain unmeasured on these cases. [Full-precision results](../data/evaluation/scientific_validation/c1_acquisition/sic_persistence.json)

## Reproduction

Use the project Python dependencies plus GDAL CLI with GRIB support. The verified environment used Python 3.12.14 and GDAL 3.10.3. From the repository root, activate the project environment. The first command acquires missing originals or checks its cache. A fresh online run can see changes to mutable catalogs. The second and third commands read only the committed evidence pack.

```bash
python -m scripts.acquire_c1
python -m scripts.verify_c1_acquisition
python -m scripts.verify_c1_acquisition --output /tmp/c1-reproduced
diff -qr data/evaluation/scientific_validation/c1_acquisition /tmp/c1-reproduced
pytest -q
ruff check .
mypy --explicit-package-bases --ignore-missing-imports polaris scripts/acquire_c1.py scripts/verify_c1_acquisition.py scripts/c1_native_current.py
```

Both verification runs produced 78 source assets or HTTP evidence records, 12 candidates and 0 eligible joint origins. The three generated JSON outputs matched byte for byte. The retained asset payloads total 31,381,839 bytes. [Eligibility implementation](../scripts/verify_c1_acquisition.py) · [Tests](../tests/test_c1_acquisition.py)

## Remaining requirement for C1

Obtain timestamped, release-traceable repeated fixes for the same Antarctic iceberg and independent verification at the specified leads. A provider-delivered regional subset of the identified RTOFS archives, including grid orientation, depth and masks, could address the separate current-input blocker. Recheck temporal and spatial support along candidate trajectories and routes, including intermediate leads. Reserve a fresh issue period and gather independent episodes before comparing coupled and independent decisions. The existing 2023 prescribed-forcing drift cases remain available for descriptive mechanism studies. [Historical validation protocol](SCIENTIFIC_VALIDATION_PROTOCOL.md)
