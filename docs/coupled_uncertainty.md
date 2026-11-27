# Phase 4 C1 coupled sea-ice and iceberg uncertainty

The expanded synthetic experiment found **71 identical route choices in 72 matched comparisons**. Coupling changed forecast CVaR on 21 of 35 candidate paths. In one high-tail-weight comparison it selected a longer route with lower held-out simulated exposure. The experiment supports a route-specific effect of dependence and gives limited evidence of a general decision benefit.

## Why the original B1 and B2 routes tied

The original balanced route was the same timed path under both pairings. On that path, all 24 forecast members had **zero exposure from iceberg proximity**. Expected exposure was 2.996 severity-hours, forecast CVaR was 4.251, and mean realized exposure was 2.764 for both methods. Reassigning whole iceberg tracks left those losses unchanged. The existing v2 results reproduced apart from runtime metadata.

The hazard model sums SIC, wind, current and iceberg proximity per member. A fixed timed path has the same expected additive loss under either pairing because each component's marginal distribution is preserved. The member-wise sum still preserves the covariance between components. The ablation checks this using the route loss variance and its decomposition into component variances and twice their covariance. CVaR is computed on the summed path-loss vector, so it can respond to re-pairing when the path encounters multiple hazards.

Travel speed and hard SIC limits use marginal SIC summaries. The iceberg hard buffer uses the nominal ensemble center. These checks preserve the same timing and feasibility across whole-track permutations in the tested cases. The per-cell joint threshold frequency could still change by one member out of 24, and fixed-path CVaR differed by up to 1.868 severity-hours. Native candidate sets matched across the pairings in all eight design–vessel combinations. The original tie persisted after ranking the common candidate union.

## Dependence and physical forcing

The simulator gives sea ice, northward wind and northward current the same autocorrelated driver. It integrates current plus 2% windage and an iceberg-specific velocity residual to obtain tracks. This is a shared-forcing model. Its nearly perfect inverse wind/current correlation is a feature of the synthetic construction.

B2 keeps the matched SIC, wind, current and track member. B1 keeps the SIC/wind/current triplet fixed and shuffles complete iceberg trajectories. All comparison members passed exact marginal matching, including track multiplicities and serial structure. At 72 hours:

| Diagnostic | B2 | Original B1 | Additional B1 permutations |
| --- | ---: | ---: | ---: |
| Domain-mean SIC correlation with northward iceberg displacement | −0.531 | +0.049 | +0.069, +0.263 |
| Northward wind correlation with iceberg displacement | −0.544 | +0.027 | +0.103, +0.218 |
| RMS track-step mismatch from wind/current velocity, m/s | 0.087 | 0.118 | 0.123, 0.129 |
| Two-hour iceberg-displacement anomaly autocorrelation | 0.997 | 0.997 | 0.997, 0.997 |

The mismatch metric includes the simulator's iceberg-specific velocity residual. It measures adherence to the shared forcing within the fixture. The held-out SIC/track displacement correlation was −0.168, weaker than the fitted B2 correlation. In the original two-feature forecast score, B2 had a lower variogram score than the original B1, and one extra B1 permutation had a lower energy score than B2. The report separates forecast dependence from route-decision performance.

## Matched experiment

The fixed configuration contains four designs over the initial and observation-corrected synthetic environments, two vessel profiles, and multipliers of 0, 1 and 3 on the objective's CVaR term. The original B1 shuffle and two additional fixed permutations give three independent comparators. The mean-exposure weight stays fixed. The corrected environment uses the existing 100 km observation correction, and all designs depart at the same absolute time.

The 24 forecast members come from blocks 48–71. All alternatives in each design are verified against the same 24 held-out blocks, 72–95, from that design's environment. Each native candidate generator runs once per pairing and vessel. The primary comparison ranks the union of these candidates at every risk setting. Each fixed path has the same expected exposure across pairings to numerical tolerance. Candidate geometry, timing and member exposure vectors appear in the JSON.

| CVaR weight multiplier | Comparisons | Different timed route | B2 lower realized exposure | B2 higher realized exposure |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 24 | 0 | 0 | 0 |
| 1 | 24 | 0 | 0 | 0 |
| 3 | 24 | 1 | 1 | 0 |

The changed decision occurred in the corrected east–west design for the research vessel, against independent permutation 173.

| Quantity | B1 permutation 173 | B2 |
| --- | ---: | ---: |
| Distance, km | 634.62 | 649.26 |
| Travel time, h | 40 | 42 |
| Forecast expected exposure, severity-hours | 3.658 | 3.308 |
| Forecast CVaR at 90%, severity-hours | 4.948 | 4.935 |
| Held-out mean exposure, severity-hours | 3.426 | 3.068 |
| Held-out CVaR at 90%, severity-hours | 5.419 | 4.928 |

The mean paired effect across the full fixed matrix was −0.005 severity-hours. The conditional block-bootstrap interval is [−0.0061, −0.0039]. This interval resamples shared environmental block IDs across all comparisons and is driven by the single route change. It does not quantify transfer to new corridors, independent weather episodes or real operations. Historical joint evaluation remains limited by the lack of matched issue-time iceberg targets.

## Reproduce

```sh
python -m scripts.evaluate_coupling_ablation --output /tmp/polaris-c1
```

The evaluator records the fixed design, file digests, per-lead and temporal diagnostics, native candidate and common-union selections, paired realized outcomes, and member-level exposure. [Results JSON](../data/evaluation/phase4/coupling_ablation.json)
