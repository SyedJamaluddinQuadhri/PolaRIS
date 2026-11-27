# Phase 3 scientific forecast calibration

Regime-aware intervals improved held-out **95% SIC coverage to 92.9%, 93.1% and 91.9%** at 24, 72 and 168 hours. They also had lower interval scores than the as-of pooled baseline at all three horizons, with wider mean intervals. The 80% results were mixed and remained below nominal coverage.

## Diagnosis and split audit

The original forecast persists the newest SIC grid available at issue. It applies one symmetric radius per lead and nominal level, fitted to pooled validation pixel errors, and clips the bounds to [0, 1]. The validation 80th-percentile radius at 24 hours was zero. The mixed-ice validation error at the same percentile was about 19 percentage points. Under the frozen 24-hour 80% interval, held-out coverage was 99.1% in forecast open water, 1.6% in mixed ice and 51.2% in compact ice. About 34.6% of all targets fell below the interval and 16.6% above it. The pooled residual distribution therefore hid strong differences by forecast regime and an asymmetry in held-out errors.

The denominator is 14,677 common finite pixel pairs per lead across 13 daily issue maps. Pixels share regional conditions and adjacent issues share inputs and forecast windows. Five test issues used inputs beyond the calibration age range of 120 hours and one second. The report separates those cases. Their coverage ordering changes with lead, so the experiment does not isolate the effect of data age.

The original calendar split kept training, validation and test targets in separate chronological windows with a seven-day target embargo. Checking publication timestamps revealed a second constraint. At the first unchanged test issue, **16 October 2026 at 00:00 UTC**, one of the 13 validation labels at 72 hours and five at 168 hours were still unavailable. The new fit freezes at that first issue and uses **13, 12 and 8** available validation labels, respectively. Each persistence input meets the original issue-time validity and availability rule. All held-out issue dates and target grids are shared across methods, and no test results enter a fit.

## Methods and results

1. **Frozen pool** reproduces the original retrospective pooled fit.
2. **As-of pool** uses the original estimator with the publication cutoff.
3. **Issue blocks** use the nominal quantile of each validation issue's absolute errors, then the same quantile across the issue quantiles. Each issue contributes one value, and the estimated target is the nominal fraction of issues reaching nominal spatial coverage within the calibration sample.
4. **Regime blocks** use the same rule within fixed forecast-SIC bands, below 15%, 15% to below 80%, and 80–100%. Each issue contributes to a band with at least five finite residuals. Bands with fewer than three contributing issues use the unstratified issue-block radius. Bands are determined from the available forecast grid.

The table gives **empirical coverage / mean interval width**, in percent and percentage points respectively. Smaller widths indicate sharper intervals. The JSON also records median width, tail miss fractions, issue-level coverage, regime and age diagnostics, fitted radii, and the proper interval score. The interval score combines width with penalties for misses, with lower values preferred.

| Nominal | Lead | Frozen pool | As-of pool | Issue blocks | Regime blocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| 80% | 24 h | 48.8 / 0.0 | 48.8 / 0.0 | 56.0 / 1.3 | 55.2 / 7.2 |
| 80% | 72 h | 55.0 / 1.3 | 54.8 / 1.3 | 54.8 / 1.3 | 52.8 / 6.3 |
| 80% | 168 h | 65.1 / 3.9 | 60.2 / 2.6 | 65.7 / 5.1 | 53.4 / 12.6 |
| 95% | 24 h | 86.8 / 15.5 | 86.8 / 15.5 | 90.4 / 29.0 | 92.9 / 27.4 |
| 95% | 72 h | 87.3 / 23.4 | 86.5 / 20.0 | 89.3 / 32.3 | 93.1 / 32.5 |
| 95% | 168 h | 86.8 / 33.4 | 85.7 / 29.0 | 89.7 / 44.3 | 91.9 / 41.4 |

At 95%, regime blocks reduced interval scores from 1.495, 1.683 and 1.873 for the as-of pool to 0.870, 0.931 and 1.185. Part of that result came from very wide intervals in open and mixed ice. For example, at 168 hours their mean widths were 96.0 and 93.8 percentage points. At 80%, regime blocks improved mixed-ice coverage across all leads and lowered overall interval scores, while their zero fitted compact-ice radii contributed to lower overall coverage at 72 and 168 hours. Unstratified issue blocks preserved 72-hour coverage and improved it at 24 and 168 hours relative to the as-of pool. All 80% methods remained undercovered. These are empirical results on one dependent sample, with no coverage guarantee.

## Iceberg interval audit

The synthetic ensemble samples whole residual blocks and integrates a shared wind/current perturbation plus iceberg-specific velocity residuals. Its radial region uses the empirical member distances around the ensemble center. The frozen synthetic 80% region covered 100.0%, 83.3% and 54.2% at 24, 48 and 72 hours. The prescribed-forcing historical hindcast instead fits radial forecast-error quantiles on validation cases. With only 3, 2 and 3 calibration cases and 11, 7 and 5 test endpoints, its 80% and 95% empirical radii coincide. The issue-time archive has zero exact matched iceberg targets at those leads, which blocks a real-data before/after calibration comparison for iceberg forecasts.

## Reproduce

```sh
python -m scripts.evaluate_forecast_calibration --output /tmp/polaris-calibration
```

The offline evaluator verifies the retained-vintage manifest and frozen baseline, and records file digests, exact fit and held-out cases, and all scores. The calibration study is separate from the operational forecast and routing path. [Machine-readable report](../data/evaluation/phase3/forecast_calibration.json)
