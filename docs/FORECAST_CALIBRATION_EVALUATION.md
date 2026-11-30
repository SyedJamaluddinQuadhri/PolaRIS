# Forecast calibration evaluation

The separate [multi-season validation](MULTISEASON_SIC_VALIDATION.md) scores both symmetric and asymmetric intervals on final-product composites. The asymmetric candidate lost calibration selection. Held-out aggregate score improved while mixed-ice coverage deteriorated. The issue-time metrics below retain their original inputs, masks and fitted parameters.

## STRICT HISTORICAL REPLAY

Registration `5d511cf` fixed the holdout, methods and primary contrast before acquisition. 13, 12 and 8 calibration issues at the respective horizons had labels available by 16 October 00 UTC. Every method uses the same valid test pixels. Water cells must pass all QA flags and temporal-interpolation checks. This selection changes the verified population relative to the older published benchmark.

| Holdout lead (h) | Nominal | Method | Coverage | Mean width (SIC fraction) | Mean interval score |
|---:|---:|---|---:|---:|---:|
| 24 | 50% | pooled | 46.6% | 0.0000 | 0.1496 |
| 24 | 50% | issue_block | 46.6% | 0.0000 | 0.1496 |
| 24 | 50% | regime_block | 51.5% | 0.0127 | 0.1451 |
| 24 | 80% | pooled | 46.6% | 0.0000 | 0.3740 |
| 24 | 80% | issue_block | 57.4% | 0.0139 | 0.3345 |
| 24 | 80% | regime_block | 54.3% | 0.0344 | 0.3391 |
| 24 | 90% | pooled | 78.8% | 0.0517 | 0.4891 |
| 24 | 90% | issue_block | 85.0% | 0.0749 | 0.4341 |
| 24 | 90% | regime_block | 83.6% | 0.0974 | 0.4414 |
| 24 | 95% | pooled | 89.1% | 0.1084 | 0.6679 |
| 24 | 95% | issue_block | 94.3% | 0.2077 | 0.4671 |
| 24 | 95% | regime_block | 91.9% | 0.1587 | 0.6069 |
| 72 | 50% | pooled | 44.7% | 0.0000 | 0.1726 |
| 72 | 50% | issue_block | 44.7% | 0.0000 | 0.1726 |
| 72 | 50% | regime_block | 47.8% | 0.0098 | 0.1668 |
| 72 | 80% | pooled | 55.0% | 0.0139 | 0.3900 |
| 72 | 80% | issue_block | 55.0% | 0.0139 | 0.3900 |
| 72 | 80% | regime_block | 51.7% | 0.0374 | 0.3865 |
| 72 | 90% | pooled | 80.8% | 0.0630 | 0.5511 |
| 72 | 90% | issue_block | 85.3% | 0.0856 | 0.5025 |
| 72 | 90% | regime_block | 82.3% | 0.0924 | 0.5093 |
| 72 | 95% | pooled | 89.2% | 0.1407 | 0.7172 |
| 72 | 95% | issue_block | 95.2% | 0.2603 | 0.4851 |
| 72 | 95% | regime_block | 94.3% | 0.2388 | 0.5195 |
| 168 | 50% | pooled | 40.8% | 0.0000 | 0.2204 |
| 168 | 50% | issue_block | 40.8% | 0.0000 | 0.2204 |
| 168 | 50% | regime_block | 43.9% | 0.0146 | 0.2118 |
| 168 | 80% | pooled | 58.6% | 0.0270 | 0.4695 |
| 168 | 80% | issue_block | 58.6% | 0.0270 | 0.4695 |
| 168 | 80% | regime_block | 47.4% | 0.0426 | 0.4936 |
| 168 | 90% | pooled | 79.6% | 0.0743 | 0.7094 |
| 168 | 90% | issue_block | 90.6% | 0.2157 | 0.4862 |
| 168 | 90% | regime_block | 87.9% | 0.1381 | 0.5894 |
| 168 | 95% | pooled | 88.9% | 0.1942 | 0.8173 |
| 168 | 95% | issue_block | 95.3% | 0.3221 | 0.5736 |
| 168 | 95% | regime_block | 95.1% | 0.3082 | 0.6027 |

At 72 h and nominal 80%, the preregistered regime-block interval score was 0.3865 versus 0.3900 for pooling (lower is better). Its coverage fell from 55.0% to 51.7% while width rose from 0.0139 to 0.0374. At 168 h the score also worsened. This holdout does not establish a general calibration improvement.

The November 80% regime intervals had zero mean width on compact-ice cells at each horizon. At 72 h compact-ice coverage was 48.3% on 5,721 pixel observations and mixed-ice coverage was 89.3% on 507. No valid forecast-classified open-water cells survived the paired mask. Calibration fitted in a period with many repeated compact-ice values does not capture all subsequent change. The full regime tables, bins and block summaries are available in the metric output.

The seven consecutive November issue dates form one prespecified block. October supplies two calendar blocks including a partial block. Overlapping targets and spatial dependence preclude independent-pixel intervals. Reported differences are descriptive. No method was selected or refitted on November.

## Next experiment

Freeze a multi-season SIC-only replication with disjoint event windows and verified vintage availability. Estimate coverage and paired interval-score differences by season, regime and input age. For historical C1 route evaluation, obtain measured timestamped Weddell tracks, documented initial release and archived as-issued wind and near-surface currents with independent route verification. Keep 3 December reserved.
