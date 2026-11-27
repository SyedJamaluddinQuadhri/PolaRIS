# Regional RTOFS current extraction and iceberg observation clocks

**Outcome.** Three as-issued global RTOFS surface prognostic fields yielded local, masked current vectors for the 26 November 2026 development pilot. The track search added zero eligible joint episodes to the 5 and 12 November census. It also identified an official 25 November chart vintage available before the pilot, with two named iceberg positions and no timestamp for either position. There are no held-out route results. [Measured results](../data/evaluation/scientific_validation/c1_followup.json) · [Prior case ledger](../data/evaluation/scientific_validation/c1_acquisition/ledger.json)

## What changed in current availability

NOMADS still served the 26 November cycle during acquisition. Its native global surface prognostic NetCDF exposes earth-relative velocity and two-dimensional geographic coordinates. Only the HDF5 ranges needed to identify and decode the cells around the two fixed sites were retained. The old 5 November NOMADS request returned HTTP 403 with “Request for Old Data”. For both old dates the complete NOAA IOOS Kerchunk cycle inventories contained five matching keys per target lead, covering global diagnostics, global ice and three regional products. None indexed the global surface prognostic field. These checks establish a working acquisition method while the product is online. They do not recover the six older fields. [NOAA operational catalog](https://www.nco.ncep.noaa.gov/pmb/products/rtofs/) · [IOOS archive](https://registry.opendata.aws/noaa-nodd-kerchunk/) · [Checksums and source URLs](../data/acquisition/c1_followup/manifest.json)

The pilot and independent reservation were frozen in Git at `dd8994d` before scoring. The pilot uses the latest fully elapsed 18:00 UTC issue at discovery, 26 November. The model cycle is 00:00 UTC that day. All three file modification clocks precede the 18:00 cutoff. This is retrospective availability evidence for the retained NOAA vintages. The native MT clock independently verified the target times. The dated cycle and file lead identify forecast initialization. [Frozen selection](../configs/c1_source_followup.json)

| Lead from pilot issue | NOAA model lead | File Last-Modified (UTC, 26 Nov) | Valid patch cells | East, north at D33A reference (m/s) | East, north at D33D reference (m/s) |
|---:|---:|---|---:|---|---|
| 24 h | 42 h | 09:16:21 | 44/44 | −0.02941, +0.15219 | +0.04231, +0.03428 |
| 48 h | 66 h | 09:16:18 | 44/44 | −0.06656, +0.14018 | +0.05560, −0.00413 |
| 72 h | 90 h | 15:11:41 | 44/44 | −0.11141, +0.14579 | +0.01328, −0.01753 |

The reference sites come from the 30 October USNIC bulletin. The samples test current availability at fixed historical coordinates. The 11 × 4 native patch spans 64.0042°S to 63.6514°S and 55.3600°W to 55.1200°W. Sampling verified the local 2D latitude/longitude mesh, CF vector directions, units, native fill values and layer identifier 1. These are the top model layer velocities in the surface prognostic product. Its exact centre depth in metres was not established. Neither the whole Weddell corridor nor the actual paths of the November icebergs are covered by this patch.

## What the new iceberg evidence supports

| Evidence | Verified observation | Eligibility consequence |
|---|---|---|
| Copernicus Sentinel-1 GRD catalog | Four point searches at the last pre-issue listed sites. For 5 November, 4 of 8 D33A scene records and 4 of 6 D33D scene records were within the preceding 96 hours and published by issue. For 12 November, the counts were 6 of 8 at each site. | Zero acquisition intervals covered issue plus exactly 24, 48 or 72 hours at any queried point. Scene IDs can repeat between nearby points. A footprint intersection does not identify an iceberg or establish its position. |
| HYDROLANT warnings, mirrored by SeaLagom | Four sampled messages dated 4, 9, 10 and 13 November include printed D33A positions. The last three give identical coordinates. The message bodies contain no clock for the individual observations. The direct NGA API returned HTTP 503 during discovery. | Mirror receipt is tracked separately. Repeated coordinates or cancellation times cannot supply independent timestamped fixes. This was a targeted sample, not an exhaustive warning census. |
| Argentine Naval Hydrographic Service iceberg point chart | Original source ZIP Last-Modified 25 November 16:40:07 UTC. Retained ranges reproduce the point shapefile, DBF and CRS. D33A and D33D have named point features. Native EPSG:3031 positions were transformed to geographic coordinates. The attributes are `id` and `NAME`. | The retained chart vintage predates the 26 November pilot. Individual observation times remain unknown. This chart also postdates the original two issues. |

The scene searches cover footprints at the last published coordinates as a geographic screen. A moving iceberg may leave these point locations. The query window and returned footprints are in the original records. No satellite position was inferred, interpolated or assigned from a receipt time. [Official chart service](https://www.hidro.gob.ar/smara/glacio/sglaciologica.asp?op=4) · [Copernicus catalog](https://catalogue.dataspace.copernicus.eu/odata/v1/Products) · [Verbatim warning samples and scene IDs](../data/evaluation/scientific_validation/c1_followup.json)

## Reproducibility and outstanding evidence

The source pack contains 68 records totaling 34,361,475 bytes. Each original byte range has a source URL, retrieval time, digest and archive modification clock where provided. Filtered HEAD records preserve source length and vintage. NOMADS supplied Last-Modified and size without a strong ETag. The reader checks the retained range digests, consistent modification timestamps and embedded model metadata. NOAA's numerical values were decoded offline on replay. [Acquisition and verification code](../scripts/c1_operational_followup.py) · [Regression tests](../tests/test_c1_operational_followup.py)

From the repository root, the acquisition uses `python -m scripts.c1_operational_followup --acquire`. The published report can be reproduced without network access:

```bash
python -m scripts.c1_operational_followup --output /tmp/c1-followup-repeat.json
cmp data/evaluation/scientific_validation/c1_followup.json /tmp/c1-followup-repeat.json
```

The independent reservation is **3 December 2026 at 18:00 UTC**, with targets on 4–6 December. It has no measured outcomes as of 27 November. Before any joint decision comparison, obtain individually timed and release-traceable iceberg origins, independent same-ID targets, SIC and forcing along the candidate trajectories and routes. Operational current files must be captured within provider retention. The pilot establishes field availability at two reference sites and provides no evidence of forecast skill.
