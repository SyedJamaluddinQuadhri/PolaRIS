# Multi-season sea-ice concentration validation

The [first seasonal experiment](MULTISEASON_SIC_EVALUATION.md) evaluated four held-out windows and rejected the learned radius floor after four calibration ties. This extension adds four disjoint windows. Both experiments verify **retrospective observation-date hindcasts** on final NOAA/NSIDC daily composites. Evidence for issue-time forecasts remains in the separate [Phase 3 report](HISTORICAL_FORECAST_VERIFICATION.md).

## Registration and data

Commit `2ad3c49` registered the second holdout, metrics, and selection rule. Commit `33eb4b3` froze the fits and selection before acquiring the targets. Development used the existing CNN and 2023 archive. Calibration reused four 2023–24 windows. The second holdout starts on 1 November 2025 and 1 February, 1 May, and 1 August 2026. Each window has two adjacent origins with shared history. The eight test windows across the two experiments are temporally disjoint. Physical event independence is unverified, and the four blocks in each test provide descriptive contrasts only.

Acquisition retained 43 G02202 V6 daily maps as regional masked grids, with provider URLs, timestamps, hashes, and QA rules. The provider returned HTTP 404 for 9 August 2026. That unavailable target excludes the second August origin at 168 h for both methods. The original dates were kept. Land, flagged SIC and temporally interpolated pixels were masked. Sources and results are in [multiseason_extension](../data/evaluation/scientific_validation/multiseason_extension/).

## Selection and held-out test

The candidate uses separate lower and upper empirical quantiles of signed residuals, weighting each contributing calibration window equally. A regime with fewer than three supported windows uses pooled offsets. The original symmetric regime-block calibration scored 0.16992 across cross-validation folds and horizons, versus 0.17971 for the asymmetric candidate. The symmetric method remained selected. The asymmetric rows below are the registered secondary comparison.

| Lead | Persistence MAE / RMSE | CNN MAE / RMSE | Persistence coverage, symmetric / asymmetric | Mean width | Interval score |
|---:|---:|---:|---:|---:|---:|
| 24 h | .0076 / .0284 | .0091 / .0286 | 95.3% / 91.8% | .0493 / .0279 | .0732 / .0647 |
| 72 h | .0125 / .0422 | .0173 / .0446 | 94.0% / 90.9% | .0650 / .0345 | .0984 / .0842 |
| 168 h | .0144 / .0486 | .0241 / .0538 | 96.5% / 91.7% | .0885 / .0603 | .1054 / .0948 |

Both point forecasts, both intervals, and all eligible regimes are recorded by block in the [results table](../data/evaluation/scientific_validation/multiseason_extension/results.json). The aggregate interval score improved with narrower intervals and coverage closer to 80%. For persistence, paired effects were favorable in all four windows at 72 and 168 h, with slight worsening in one 24 h window. Mixed-ice coverage fell at every lead, from 76.6%, 63.2%, and 83.3% to 71.2%, 60.2%, and 64.1%. At 72 h the mixed-ice score also worsened from .7343 to .7791. Open water was scored in at most two windows. Compact ice retained over 92% coverage with the asymmetric candidate and zero-width fractions were zero for both interval methods. No acceptable maximum width was registered. The candidate narrowed mean width at each lead.

Phase 3's compact-ice zero radius came from repeated zero residuals in the two-stage empirical fit. The [calibration diagnosis](FORECAST_CALIBRATION_EVALUATION.md) documents the original result. The second seasonal test cannot identify causal effects of input latency, model error and seasonal or sensor differences. Adjacent origins and spatially correlated grids share conditions, so no pixel-level confidence intervals were computed. Full predictive distributions were unavailable for CRPS.

These results support the existing controlled synthetic C1 mechanism study. Operational uncertainty calibration and historical joint route validation remain unresolved. [Controlled coupling replication](CONTROLLED_COUPLING_REPLICATION.md)

## Offline reproduction

```bash
python -m scripts.extend_multiseason_sic calibration
python -m scripts.extend_multiseason_sic evaluation
pytest -q
ruff check .
mypy --explicit-package-bases --ignore-missing-imports polaris scripts/multiseason_sic.py scripts/extend_multiseason_sic.py
```

Add `--acquire` to the evaluation command to acquire absent grids. Archived regional grids and manifests permit deterministic replay.
