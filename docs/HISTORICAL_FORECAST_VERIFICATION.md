# Historical forecast verification

## STRICT HISTORICAL REPLAY

NOAA/NSIDC G10016 V4 daily Southern Hemisphere SIC, retained vintages on the frozen Weddell regional grid. The last eligible observation had completed its measurement window and passed its file creation and HTTP last-modification clocks by 00 UTC on the issue date. These clocks bound availability of the retained vintage. They do not reconstruct earlier discarded revisions. Leads identify daily composite target dates, not instantaneous SIC measurements.

The registered forward holdout contains 16–22 November 2026 issues. The 29 November target returned HTTP 404 during acquisition, excluding the last 168 h forecast. The October test dates had been examined previously. Across the two windows there are 20 distinct strict issue dates. Adjacent windows overlap. Independent storm or ice-event counts are unknown.

| Period | Lead (h) | Issues | Matched pixel observations | MAE | RMSE | Bias |
|---|---:|---:|---:|---:|---:|---:|
| archived_test | 24 | 13 | 12800 | 0.0451 | 0.1045 | +0.0276 |
| archived_test | 72 | 13 | 12623 | 0.0491 | 0.1158 | +0.0318 |
| archived_test | 168 | 13 | 12272 | 0.0517 | 0.1250 | +0.0336 |
| forward_holdout | 24 | 7 | 6293 | 0.0374 | 0.0838 | +0.0192 |
| forward_holdout | 72 | 7 | 6228 | 0.0431 | 0.0957 | +0.0272 |
| forward_holdout | 168 | 6 | 5274 | 0.0551 | 0.1178 | +0.0418 |

SIC units are fractions. Bias is prediction minus observation. The issue-time PolaRIS point forecast is persistence, so its paired MAE and RMSE differences from persistence are exactly zero. Calibrating the interval leaves the point estimate unchanged. The archived CNN expects a history ending on its origin date. Its trained lead definitions do not align with a delayed NRT input.

## RETROSPECTIVE HINDCAST

The frozen CNN and persistence use the same last-observation mask and target cells on 12 test dates from 27 September through 8 October 2023. Final-product QA is restricted to flag zero. Contemporaneous release could not be established.

| Lead (h) | CNN MAE | Persistence MAE | CNN RMSE | Persistence RMSE |
|---:|---:|---:|---:|---:|
| 24 | 0.0138 | 0.0128 | 0.0278 | 0.0281 |
| 72 | 0.0247 | 0.0211 | 0.0498 | 0.0490 |
| 168 | 0.0350 | 0.0273 | 0.0696 | 0.0671 |

### Iceberg endpoint diagnostics

The Phase 1 census contains 116,720 original-position pairs from 162 IDs with calendar dates. The Phase 2 development ledger has 32 pairs at each nominal spacing, 96 total, seven IDs. All have endpoint SIC, wind and near-surface current coverage. Missing clocks exclude all three horizons from exact verification. Publication evidence is also missing for the origins. Strict joint cases and exact retrospective joint cases both total zero.

The table below uses a separate archived test of two icebergs with prior fixes. It gives mean WGS84 geodesic distance (km) to the next observed endpoint at each calendar spacing. The wind-only run uses the existing integration with its 2% windage, suppressing currents on the common support. ERA5 wind and depth-specific GLORYS currents were prescribed, including future forcing. These paired comparisons cannot apportion forcing error versus model error.

| Calendar days | Pairs | Stationary | Constant velocity | Wind only | Current only | Wind + current |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 11 | 5.72 | 6.88 | 12.07 | 5.13 | 12.31 |
| 2 | 7 | 4.85 | 6.20 | 21.21 | 6.51 | 21.90 |
| 3 | 5 | 4.53 | 10.88 | 32.77 | 3.75 | 32.91 |

Exact-hour FDE, ADE, direction error, ensemble radial coverage and sharpness are **NOT EVALUABLE**. For the calendar-day diagnostic alone, validation-fitted 80% wind-plus-current radii were 9.29 km (27.3% coverage), 14.04 km (14.3% coverage), 20.66 km (0.0% coverage) in order of increasing spacing. The 95% radii coincide on these sparse calibration sets. No event-level confidence intervals are supported.

## SYNTHETIC / SIMULATION

Empirical ensemble CRPS on 24 held-out simulator realizations conditional on the same issue was 0.0172 at 24 h, 0.0322 at 48 h, 0.0254 at 72 h. The archive supplies intervals around historical SIC point forecasts, so historical CRPS is unavailable.

## Reproduction

Run the following from the repository root with the scientific dependencies recorded in `verification_manifest.json`. Offline evaluation uses the retained regional arrays and model checkpoint.

```bash
python -m scripts.verify_historical_forecasts
python -m scripts.report_forecast_verification
```

The source-vintage list, cutoff, masks, fits, per-issue scores, dated trajectories, forecast grids and machine-readable tables are in [forecast_verification](../data/evaluation/scientific_validation/forecast_verification/). The source cube can be rebuilt with `python -m scripts.prepare_verification_sic` using matching original bytes.
