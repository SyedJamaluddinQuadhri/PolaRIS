# Multi-season sea-ice forecast verification

## RETROSPECTIVE HINDCAST

Registration `f6dce4d` preceded access to test outcomes. Checkpoint `b55d597` fixed the policy, CNN weights by SHA-256, fit and scoring implementation before retrieval of the evaluation maps. Test outcomes were scored once. Eight quarterly windows cover austral spring, summer, autumn and winter in each partition. Within each window, the 15th and 16th share targets and inputs. The reporting unit is the seasonal window. Four nonoverlapping evaluation blocks do not establish four statistically independent weather events.

The frozen model was developed on 2023 data ending October 15. Calibration origins were November 2023 and February, May and August 2024. Evaluation origins were November 2024 and February, May and August 2025. Each origin uses the three daily maps ending on its date, with verification on the exact target dates. All forecasts share the valid-water origin and target mask. Persistence is also the current PolaRIS SIC point forecast. Its interval uses the existing regime-block method refitted on the four calibration windows. The CNN checkpoint was used without training.

### Paired held-out results

Equal-weight means of four window metrics. Errors, widths and scores use SIC fractions. Coverage is for nominal 80% intervals.

| Hours | Forecast | MAE | RMSE | Bias | Coverage | Width | Interval score |
|---:|---|---:|---:|---:|---:|---:|---:|
| 24 | cnn | 0.0127 | 0.0342 | -0.0034 | 93.8% | 0.0573 | 0.0890 |
| 24 | persistence | 0.0120 | 0.0354 | -0.0026 | 93.8% | 0.0525 | 0.0923 |
| 72 | cnn | 0.0198 | 0.0448 | -0.0010 | 94.1% | 0.0862 | 0.1185 |
| 72 | persistence | 0.0159 | 0.0437 | +0.0031 | 94.7% | 0.0700 | 0.1106 |
| 168 | cnn | 0.0306 | 0.0671 | +0.0015 | 90.1% | 0.1027 | 0.1741 |
| 168 | persistence | 0.0219 | 0.0603 | +0.0113 | 93.8% | 0.0931 | 0.1527 |

The CNN increased MAE at all three horizons. Its 24 h RMSE and interval score were slightly lower. At 72 and 168 h persistence had the lower interval score. All six aggregate coverages exceeded nominal. These models supply intervals without an identified full predictive distribution, so historical CRPS is unavailable.

| CNN minus persistence interval score | Nov 2024 | Feb 2025 | May 2025 | Aug 2025 | Range |
|---|---:|---:|---:|---:|---:|
| 24 h | +0.0029 | -0.0159 | -0.0007 | +0.0005 | -0.0159 to +0.0029 |
| 72 h | +0.0135 | -0.0010 | +0.0085 | +0.0105 | -0.0010 to +0.0135 |
| 168 h | -0.0048 | +0.0290 | +0.0286 | +0.0329 | -0.0048 to +0.0329 |

### Calibration decision and compact ice

The earlier issue-time November study used a two-stage empirical quantile. When enough individual issues have an 80th percentile absolute compact-ice residual of zero, the 80th percentile of those radii is also zero. Reconstruction of the archived 72 h compact fit found 9,683 exact zero errors among 11,487 calibration cells. Eleven of its 12 issue-level radii were zero, reproducing the final radius of zero without fallback. See [per-issue diagnostics](../data/evaluation/scientific_validation/multiseason/november_fit_diagnostic.json). Only 48.3% of its November compact test pixels were covered. A forecast clipped at concentration one can have an asymmetric residual distribution.

We preregistered a radius floor equal to the median nonzero absolute error within each input regime. All four leave-one-window-out 72 h persistence interval scores tied, so the registered rule kept the baseline. In the final seasonal compact fit, 61.4% of 6,500 residuals were exactly zero, the fitted baseline radius was 0.05 and the proposed floor was 0.03. The floor added no width there. The selected policy has zero paired difference from the baseline by construction. No alternative was chosen after test scoring. No open-water samples supported the 72 h persistence fit under this strict QA mask.

### Interpretation and provenance

NOAA/NSIDC G02202 V6 final daily composites provide a common retrospective input to the CNN and persistence. Dates follow the observation day, without evidence of contemporaneous publication. Phase 3 used delayed near-real-time inputs. The higher seasonal coverage here cannot establish that November issue-time undercoverage is fixed. The source sensor also changes from F17 in 2024 to AMSR2 in 2025. Four windows cannot disentangle sensor, year and season effects. The spatial grid is shared, daily origins overlap, and no pixel-level confidence intervals or significance tests are warranted.

The eight regional cubes and per-window source manifests retain all 88 daily URLs, raw checksums, retrieval and modification timestamps, surface-mask checksum and derived regional checksums. Acquisition read the raw daily files into temporary storage and retained the regional arrays for offline replay. Source SIC uses EPSG:3412 with nearest native-cell sampling onto the frozen EPSG:3031 grid. Only water cells with QA zero and no temporal interpolation enter scoring.

### Reproduction

From the repository root, the following commands reproduce the locked fit and held-out estimates using the retained cubes. Add `--acquire` to retrieve missing cubes from the source. Reproduction uses the registered decisions and does not initiate a new model-selection cycle.

```bash
python -m scripts.multiseason_sic calibration
python -m scripts.multiseason_sic evaluation
pytest -q tests/test_multiseason_sic.py
```

[Registration](../configs/multiseason_sic.json) · [Model selection and per-regime diagnostics](../data/evaluation/scientific_validation/multiseason/fit.json) · [Window-level scores and aggregate statistics](../data/evaluation/scientific_validation/multiseason/results.json)
