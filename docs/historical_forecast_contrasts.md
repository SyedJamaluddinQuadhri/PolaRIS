# Paired historical forecast contrasts

## Issue-time sea-ice intervals

At the protocol's primary SIC endpoint (72 hours, 80% nominal), the mean of the 13 per-issue interval scores was **0.73138 for the as-of pool and 0.59981 for the regime-specific issue-block fit**. The paired difference, regime-specific minus pooled, was **−0.13157**. Lower scores are preferable. All 13 issue differences were negative. The unstratified issue-block fit tied the as-of pool on every issue.

| As-of interval method | Mean issue score | Empirical pixel coverage | Mean interval width in SIC percentage points |
|---|---:|---:|---:|
| Pooled residuals | 0.73138 | 54.84% | 1.33 |
| Issue blocks | 0.73138 | 54.84% | 1.33 |
| Regime-specific issue blocks | 0.59981 | 52.80% | 6.30 |

The regime-specific fit improved the interval score while overall coverage fell further below nominal. The point forecast in each method was the same issue-time persistence grid. At 72 h, its MAE was 0.0770 and RMSE was 0.1795 in SIC fraction across 14,677 common cells. All methods used the same 12 calibration labels published before the first test issue. The analysis verified issue, input and target identities against the eligibility rules before applying the archived fits. It measured every issue separately and reconciled the pixel-weighted scores against the frozen Phase 3 report. The output records per-issue scores and paired differences at 24/72/168 h and both nominal levels. Point errors are also recorded by forecast SIC regime. The archived calibration report contains the coverage, width and calibration-error breakdowns by horizon and regime. [Paired results](../data/evaluation/scientific_validation/forecast_contrasts.json) · [Frozen calibration results](../data/evaluation/phase3/forecast_calibration.json)

## Prescribed iceberg hindcast

At the primary 48-hour endpoint, the mean geodesic final displacement error was **21.90 km for wind plus current and 6.20 km for constant velocity**. Wind plus current increased error by **15.70 km on average**, losing six of seven endpoint comparisons. Position persistence averaged 4.85 km, and current-only drift averaged 6.51 km. The seven targets came from two bergs. A23A contributed two targets with a mean wind-plus-current penalty of 13.07 km; A76C contributed five with a mean penalty of 16.75 km.

Across the four test origins with complete 24/48/72 h tracks, the archived mean displacement errors were 2.09 km for position persistence, 5.99 km for constant velocity, 2.88 km for current only and 20.75 km for wind plus current. Coverage and radial sharpness remain descriptive because calibration supplied only three, two and three endpoints at those leads. [Prescribed drift metrics and radii](../data/archive/prescribed_iceberg_metrics.json)

The score differences and per-berg breakdown are descriptive checks on previously inspected dates. Adjacent SIC forecasts reused weather windows and inputs; repeated iceberg endpoints share tracks. The study design calls for independent blocks before confirmatory testing. No significance test or operational drift conclusion is supported here.

## Additional source checks for joint navigation

The retained BYU v8 raw ZIP (SHA-256 `47d899c8bb1c3266d0b8c94a6f87c435dc68827a53f39dea3d78fe68ccc40cae`) yielded zero original-flag ASCAT rows and zero original-flag NIC rows for the full 2026 SIC study window and projected region. In the separate 2026 USNIC snapshot census, same-berg date pairs numbered 0/0/0 at 24/48/72 h and **six at 168 h**. Those six weekly pairs fall beyond the 72-hour route horizon and lack original issue-time publication evidence. Extending the target horizon would change the research question. Decoding more atmospheric or ocean forecast objects alone cannot provide the missing iceberg observations.

Reproduce the contrasts with `python -m scripts.evaluate_historical_contrasts`. The supplementary source check below requires the raw BYU download used to build the archive.

```python
from datetime import date
from pathlib import Path
from polaris.data import config, sensor_tracks
from polaris.historical_eligibility import checked, distinct_pairs, read_json

archive = Path("data/archive")
region = config("region")
period = [date.fromisoformat(region[k]) for k in ("nrt_start", "nrt_end")]
digest = read_json(archive / "prescribed_iceberg_metrics.json")["input_digests"]["byu_consolidated_archive"]
raw = checked(Path("data/raw/byu-icebergs-v8.zip"), digest)
for sensor in ("ascat", "nic"):
    print(sensor, len(sensor_tracks(raw, period, region["historical_bounds_m"], sensor)))
snapshots = read_json(archive / "operational_archive_audit.json")["usnic"]["snapshots"]
fixes = {(r["iceberg_id"], date.fromisoformat(r["observation_date"]))
         for snapshot in snapshots for r in snapshot["regional_positions"]}
print({h: distinct_pairs(fixes, h) for h in (24, 48, 72, 168)})
```

The next joint study requires release-stamped origin and prior fixes, same-berg independent targets with subdaily valid times, and numeric as-issued SIC/wind/current coverage for the same frozen corridors and leads. The present archive yields zero eligible episodes. Independent confirmation of the feasible SIC-only results also needs a separately reserved season.

## Follow-up on the public forecast objects

A bounded online check used the **first** frozen midnight issue, 16 October 2026 00:00 UTC, and a 24-hour benchmark lead. The prior 15 October 00:00 UTC forecast cycle reached the required valid time at forecast hour 48. Both source objects still matched their frozen ETags, byte sizes and issue-time release cutoffs.

GFS contained both 10 m wind components in m/s. GDAL decoded their cycle and valid time and returned finite wind at all six fixed corridor endpoints. For example, the control start had u = 0.8772 and v = 1.6280 m/s. The probe fetched 1,912,608 bytes of GRIB messages using the published index. This verifies six endpoint samples for a single valid time. Numeric route-wide, multi-lead wind coverage remains unverified.

The matched RTOFS diagnostic file contains `u_barotropic_velocity` and `v_barotropic_velocity`. These velocities are depth-averaged. The other fields are sea-surface height and boundary/mixed-layer thicknesses. None supplies the near-surface current vector required by the drift model. The original object-availability counts describe release timing only. No substitute current was passed to the model. The public cycle listing also showed regional 3-D netCDF forecast-hour-48 files for US East, US West and Alaska, outside the Antarctic study region.

Reproduce with `python -m scripts.probe_issued_forcing --output /tmp/polaris-issued-forcing.json` on a host with network access, the GDAL CLI (`gdalinfo`, `gdallocationinfo`), fsspec HTTP support and h5py. Production and offline tests do not require live access to the archives. The saved artifact includes native variable names, release metadata, wind message ranges and digest, and sampled locations and values. [Live source-check result](../data/evaluation/scientific_validation/issued_forcing_probe.json)
