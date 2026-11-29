# Antarctic iceberg telemetry and endpoint sea ice

**Zero release-traceable joint episodes were added.** One Weddell Sea deployment had published endpoints three calendar days apart. Its endpoint displacement was 17.03 km, and historical daily sea-ice concentrations at the two endpoint cells were 23% and 0%. Both locations lie outside the frozen Weddell navigation box. This descriptive result uses dates and two positions. Travel distance along the path, exact elapsed hours and intervening exposure remain unknown. [Endpoint ledger and native cell records](../data/evaluation/scientific_validation/iceberg_telemetry.json)

## Weddell Sea deployments

Schodlok, Hellmer, Rohardt and Fahrbach's deployment table contains 51 rows from 39 distinct transmitters. Twelve transmitter IDs occur on multiple deployments. The verifier joins endpoints only within a deployment and keeps the source ordinal and deployment date. It excludes two pairs with publisher-flagged coordinates from distance calculations. Of 49 usable pairs, three have both endpoints inside the project's navigation box. None of those three spans one, two or three calendar days. Across all locations there were zero one-day pairs, zero two-day pairs and one three-day pair. These counts concern the released endpoint table. The study paper describes additional measurements between endpoints. [PANGAEA dataset, CC BY 3.0](https://doi.org/10.1594/PANGAEA.854974) · [Study](https://doi.org/10.1029/2004JC002661)

For deployment 49, transmitter 14955, we computed WGS84 ellipsoidal distance from the reported coordinates. Before acquiring the ice fields, checkpoint `01257a3` specified nearest native-cell sampling for every qualifying pair, including out-of-domain results and missing cells. The existing NOAA/NSIDC reader verified the native EPSG:3412 grid, fraction scale and QA masks. Both cells passed the existing water and temporal-interpolation checks. The final zero carries both Bootstrap and NASA Team weather-filter bits. It describes the filtered product estimate at 25 km resolution. Both retained F13 v6 files were created on 1 October 2025, long after deployment. [Sampling rule](../configs/c1_telemetry.json) · [Source files and acquisition log](../data/acquisition/c1_telemetry/manifest.json)

| Endpoint | Published date | Latitude | Longitude | SIC | QA / temporal flag |
|---|---|---:|---:|---:|---|
| Deployment | 19 Dec 2002 | −64.868° | 0.283° E | 0.23 | 0 / 0 |
| Last transmission | 22 Dec 2002 | −64.749° | 0.5078° E | 0.00 | 3 / 0 |

Deployment time and original dissemination time are absent from the table. A daily transmission schedule described in the paper cannot establish the time of deployment. No 72-hour track score was calculated.

## Ross Sea GPS stations

MacAyeal and colleagues instrumented Antarctic icebergs with GPS and weather stations. The USAP-DC listing exposes seven text files and an overview image. All seven original station preview headers identify a common interpolated timeline and direct readers to MATLAB for the original observation series. No MATLAB file appeared among the eight listed downloads. The guide describes native time, position, raw telemetry and error fields. Treating a regular 20-minute grid as independent fixes risks crediting information from a later observation to an earlier one. [USAP-DC dataset and authors](https://www.usap-dc.org/view/dataset/609350) · [Provider guide](https://www.usap-dc.org/readme/609350)

The records also distinguish station identity from iceberg identity. Stations M1 and M2 were on B15A before the split and B15J afterward. The Drygalski station initially sat on an ice tongue. Nascent is an ice-shelf site. A future raw-data evaluation must respect those transitions. The official guide's legacy FTP endpoint refused the connection during this check. Its HTTPS counterpart returned 503. A probe of the NSIDC DAAC host reached Earthdata sign-in, which establishes neither presence nor absence of a native file. No individual transmission release log was obtained.

## Reproduction

The committed evidence pack includes the public USAP catalog, seven source previews, the provider PDF, the deployment table and two original SIC files, totaling 1,138,892 source bytes across 12 records. The verifier reuses the checksummed ancillary mask in the earlier C1 pack. It runs offline by default.

```bash
python -m scripts.verify_iceberg_telemetry --acquire
python -m scripts.verify_iceberg_telemetry --output /tmp/telemetry-replay.json
cmp data/evaluation/scientific_validation/iceberg_telemetry.json /tmp/telemetry-replay.json
```

The next requirement for an exact-lead archival drift benchmark is the native, non-interpolated time/position series with quality flags and station lineage. A contemporaneous release record plus matched as-issued forcing would also be required for historical C1 replay. The 3 December 2026 independent reservation remains open.

## Frozen-region observation census, 29 November 2026

The full BYU consolidated v8 archive and 15 USNIC CSV bulletins returned for 18 August–29 November 2026 yielded **116,720 distinct original-position date pairs across 162 archive iceberg IDs**. The pairs span 23 July 1978–30 April 2026. This is a census of positions reported on calendar dates. The exact UTC observation times and original per-fix release clocks are unknown. Consequently no pair verifies an exact 24-, 48- or 72-hour trajectory and none supports strict replay. [Summary](../data/evaluation/scientific_validation/berg_census/summary.json)

| Days between reported positions | Original pairs | Maximum nonoverlapping pairs within IDs | Both endpoints near the same corridor | Exact retrospective cases | Strict replay |
|---:|---:|---:|---:|---:|---:|
| 1 | 39,367 | 20,367 | 871 | 0 | 0 |
| 2 | 38,848 | 14,063 | 729 | 0 | 0 |
| 3 | 38,505 | 10,766 | 624 | 0 | 0 |

Across all leads together, at most **21,177** intervals have no shared date within an iceberg ID. Counts by lead cannot be added to obtain this number. Environmental dependence across different icebergs and repeated visits prevents interpreting this as a statistically independent sample size.

The ledger covers all 647 CSV members in the retained BYU archive, including unnamed tracks with source-assigned identifiers. Of 78,229 regional position rows, 49,562 carry the original-position flag, 28,637 carry flag zero and 30 are USNIC bulletin positions. Source-reported fixes can themselves be analyst- or satellite-derived estimates. Positional uncertainty is unquantified. Multiple sensors on one berg-day can disagree. They remain separate linked records; no sensor average or daily UTC hour was assigned.

The compressed pair table enumerates **163,727** same-ID date pairs one to three days apart with both endpoints inside the frozen box. Both original and interpolation-only candidates are retained. Each row links to its endpoint records by one-based data-row number in the positions table (header excluded). A pair counts once when each day has at least one original regional position. The two endpoint sources may differ. A position's source member identifies the original CSV or bulletin, and the sensor field identifies the source column. In the two timed eligibility columns, zero means excluded. [Pairs](../data/evaluation/scientific_validation/berg_census/pairs.csv.gz) · [Positions](../data/evaluation/scientific_validation/berg_census/positions.csv.gz)

**Source accounting.** The new [acquisition manifest](../data/acquisition/berg_census/manifest.json) records original URLs, SHA-256 digests, retrieval clocks and available HTTP metadata for all three official catalog pages, the USNIC search response and dated bulletins, and BYU's reader. The [original BYU v8 ZIP and digest](../data/acquisition/c1_v1/manifest.json) and the [USAP station previews and guide](../data/acquisition/c1_telemetry/manifest.json) were already available. BYU's page asserts university copyright and reserves rights. No broader redistribution grant was established. USAP-DC lists CC BY-NC 4.0 for the Ross dataset. A product-specific license grant for the USNIC CSVs was not established from the archived listing. The dated bulletin filenames identify product vintages. Current web metadata and file modification times do not prove per-observation historical release.

The BYU catalog advertises coverage through 22 April 2025. The actual v8 ZIP contains later regional observations. Respectively 721, 705 and 719 original pairs at one, two and three days end after the advertised limit. The counts above include those rows, retaining their source dates for sensitivity analysis. USAP's seven interpolated Ross station exports remain outside this geographic census. The catalog still lists no native MATLAB download. [BYU](https://www.scp.byu.edu/data/iceberg/database1.html) · [USNIC](https://usicecenter.gov/Products/Antarcicebergs) · [USAP-DC](https://www.usap-dc.org/view/dataset/609350)
