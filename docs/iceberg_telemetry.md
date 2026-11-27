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
