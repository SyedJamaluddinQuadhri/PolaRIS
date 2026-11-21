# Source inventory

| Source | Pilot status | Limitations |
|---|---|---|
| [NOAA/NSIDC final CDR v6 G02202](https://nsidc.org/data/g02202/versions/6) | 76 daily Southern Hemisphere NetCDF files and static surface mask, 1 August to 15 October 2023. Original grid EPSG:3412, 25 km. | Source files were reprocessed after the pilot dates. Historical operational availability is unverified. |
| [NOAA/NSIDC near-real-time CDR v4 G10016](https://nsidc.org/data/g10016/versions/4) | 79 public daily files from August–November 2026. Source creation, temporal coverage and HTTP modification times are recorded. | The retained vintage metadata support a conservative availability cutoff. Historical service uptime was not independently reconstructed. |
| [USNIC Antarctic Iceberg Data](https://usicecenter.gov/Products/Antarcicebergs) and [BYU consolidated database v8.0](https://www.scp.byu.edu/data/iceberg/database1.html) | 47 original-report-flagged USNIC positions, 9 named icebergs, same pilot dates. | Original publication times are unavailable. The USNIC-only series has no exact 24, 48, and 72 hour holdout pairs. A separate benchmark uses 95 original flagged ASCAT-series fixes for seven named icebergs in the same archive. |
| [ERA5 via Google Public ARCO v3](https://github.com/google-research/arco-era5) | 76 bounded days of 10 m winds. The hourly fields match the ocean product's native valid timestamps. | Reanalysis only. The frozen manifest records the retrieved Zarr objects, checksums and metadata. |
| [GLORYS12V1](https://data.marine.copernicus.eu/product/GLOBAL_MULTIYEAR_PHY_001_030/description) | 76 bounded days of daily near-surface currents from the provider-published STAC time-chunked asset. | Reanalysis only. The original availability timestamps are unknown. |
| Sentinel-1 / SAR | Optional extension. | No SAR input in this pilot. |

The archive explicitly separates observation date, product creation, and retrieval time. Read `data/archive/source_manifest.json` for URLs, access dates, versions, exact digests, source grids, and units. The USNIC size fields retain the provider's raw values in nautical miles and are unused by the historical drift baseline.

## Reproduce the public prescribed-forcing source

```sh
python -m scripts.fetch_public_forcing
python -m scripts.evaluate_prescribed
```

The scripts retrieve only the public chunks needed for the projected study grid and days. The combined cube preserves the original SIC QA and the native forcing valid times. Reanalysis availability is blank and the issue-time filter excludes it. The alternate input path below accepts provider NetCDF subsets.

## Supplying reanalysis NetCDF subsets

Use the [CDS API setup](https://cds.climate.copernicus.eu/en/how-to-api) to request a regional NetCDF subset for `10m_u_component_of_wind` and `10m_v_component_of_wind`, 2023-08-01 through 2023-10-15. Choose the grid area `[north, west, south, east] = [-60, -72, -70, -39]`. Include the common native time step where available. Include temperatures and pressure only when a downstream experiment uses them.

A corresponding surface ocean subset can be requested through the [Marine Toolbox](https://toolbox-docs.marine.copernicus.eu/en/stable/command-line-interface.html) after credential setup.

```sh
copernicusmarine subset --dataset-id cmems_mod_glo_phy_my_0.083deg_P1D-m \
  --variable uo --variable vo --start-datetime 2023-08-01 --end-datetime 2023-10-15T23:59:59 \
  --minimum-longitude -72 --maximum-longitude -39 --minimum-latitude -70 --maximum-latitude -60 \
  --minimum-depth 0 --maximum-depth 1 --output-directory data/raw --output-filename glorys.nc
python -m scripts.prepare_forcing --era5 data/raw/era5.nc --glorys data/raw/glorys.nc
```

If provided, a `filename.nc.json` sidecar can record each retrieval timestamp, provider release, and request parameters. The adapter creates a separate EPSG:3031 forcing dataset and manifest. It preserves native valid times and masked inputs through a spatial nearest-cell transformation and exact-time outer join. The source components remain east and north in m/s. Transform vectors to projected axes before drift integration. The adapter leaves original publication times blank and the realistic replay filter excludes such rows. This alternate NetCDF path remains available alongside the reproduced public-Zarr hindcast.

## Operational forecast archive audit

`python -m scripts.audit_operational_archive` checks public forecast-object metadata for prior-cycle GFS and RTOFS against the held-out SIC issues, and downloads the official dated USNIC report vintages for a regional target census. The frozen JSON records individual forecast release times and lists the exact short-lead count. [NOAA GFS](https://registry.opendata.aws/noaa-gfs-bdp-pds/), [NOAA RTOFS](https://registry.opendata.aws/noaa-rtofs/), [USNIC product catalog](https://usicecenter.gov/Catalog/AntarcIceberg)
