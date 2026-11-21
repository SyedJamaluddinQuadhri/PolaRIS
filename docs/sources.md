# Source inventory

| Source | Pilot status | Limitations |
|---|---|---|
| [NOAA/NSIDC final CDR v6 G02202](https://nsidc.org/data/g02202/versions/6) | 76 daily Southern Hemisphere NetCDF files and static surface mask, 1 August to 15 October 2023. Original grid EPSG:3412, 25 km. | Source files were reprocessed after the pilot dates. Historical operational availability is unverified. |
| [NOAA/NSIDC near-real-time CDR v4 G10016](https://nsidc.org/data/g10016/versions/4) | Reviewed as the operational-style candidate specified in the blueprint. Final CDR v6 was used for the retrospective pilot. | A historical replay requires the original contemporaneous products and their publication timestamps. |
| [USNIC Antarctic Iceberg Data](https://usicecenter.gov/Products/Antarcicebergs) and [BYU consolidated database v8.0](https://www.scp.byu.edu/data/iceberg/database1.html) | 47 original-report-flagged USNIC positions, 9 named icebergs, same pilot dates. | Original publication times are unavailable. Exact 24, 48, and 72 hour holdout pairs are absent. Named tracks are limited to large icebergs. |
| [ERA5 single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels) | Source and cadence reviewed, no subset retrieved. | CDS access token and accepted product terms are required. Reanalysis future forcing is reserved for prescribed hindcast. |
| [GLORYS12V1](https://data.marine.copernicus.eu/product/GLOBAL_MULTIYEAR_PHY_001_030/description) | Source and surface-current interface reviewed, no subset retrieved. | The provider's documented service uses Copernicus Marine credentials. Original operational archive still needed for issue-time replay. |
| Sentinel-1 / SAR | Optional extension. | No SAR input in this pilot. |

The archive explicitly separates observation date, product creation, and retrieval time. Read `data/archive/source_manifest.json` for URLs, access dates, versions, exact digests, source grids, and units. The USNIC size fields retain the provider's raw values in km and are unused by the historical drift baseline.

## Supplying reanalysis data

Use the [CDS API setup](https://cds.climate.copernicus.eu/en/how-to-api) to request a regional NetCDF subset for `10m_u_component_of_wind` and `10m_v_component_of_wind`, 2023-08-01 through 2023-10-15. Choose the grid area `[north, west, south, east] = [-60, -72, -70, -39]`. Include the common native time step where available. Include temperatures and pressure only when a downstream experiment uses them.

A corresponding surface ocean subset can be requested through the [Marine Toolbox](https://toolbox-docs.marine.copernicus.eu/en/stable/command-line-interface.html) after credential setup.

```sh
copernicusmarine subset --dataset-id cmems_mod_glo_phy_my_0.083deg_P1D-m \
  --variable uo --variable vo --start-datetime 2023-08-01 --end-datetime 2023-10-15T23:59:59 \
  --minimum-longitude -72 --maximum-longitude -39 --minimum-latitude -70 --maximum-latitude -60 \
  --minimum-depth 0 --maximum-depth 1 --output-directory data/raw --output-filename glorys.nc
python -m scripts.prepare_forcing --era5 data/raw/era5.nc --glorys data/raw/glorys.nc
```

If provided, a `filename.nc.json` sidecar can record each retrieval timestamp, provider release, and request parameters. The adapter creates a separate EPSG:3031 forcing dataset and manifest. It preserves native valid times and masked inputs through a spatial nearest-cell transformation and exact-time outer join. The source components remain east and north in m/s. Transform vectors to projected axes before drift integration. The adapter leaves original publication times blank and the realistic replay filter excludes such rows. Provider calls and a real-data physics hindcast are pending.
