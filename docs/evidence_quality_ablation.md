# Phase 5 evidence-quality ablation (C2)

## Audit and decision policy

Evidence quality describes the support for a decision. The hazard field estimates the frequency of a specified threshold event across valid ensemble members and integrates severity along a route. The event is a vessel SIC-limit exceedance or modeled tracked-iceberg entry into the clearance buffer. A finite frequency of zero means no valid member met that event definition in the modeled sample.

Before Phase 5, a nonfinite or out-of-range observed SIC value could be classified as observed when its explicit missing flag was unset. Lead-zero and later queries now apply the same physical validity check to the observation, even when all forecast members are finite. The point hazard, environment, and SIC forecast API views withhold estimates at these cells, and the strict graph excludes them. A zero-length hazard-only replay now carries the starting cell's evidence warnings, so an ineligible origin cannot publish zero route exposure. Both defects were reproduced in regression tests before correction.

| Evidence condition | Point interpretation | Route decision |
|---|---|---|
| Fresh, valid and fully supported | Observed assessment at lead zero and forecast assessment thereafter | Eligible subject to physical constraints |
| Review-age SIC or iceberg observation, or high member disagreement | Low confidence with explicit reasons. Age alone leaves the conditional ensemble calculation unchanged | Review on new warnings; the route can remain eligible |
| Explicitly withheld or invalid SIC observation | Insufficient evidence; exposed point estimates are unavailable | Strict graph blocks the affected area |
| Too-old observation or missing/invalid observation age | Insufficient evidence; a finite point frequency, when available, is conditional on the held forecast | Strict graph blocks the affected area; unsupported route exposure is withheld |
| Partial or absent numerical support | Point frequency uses valid members at or above 75% support. Below 75% the point estimate is unavailable | Both policies require every member at all occupied and clearance cells |

SIC ages above 24 hours trigger review and ages above 120 hours exclude a cell. Iceberg ages above 48 hours trigger review and ages above 96 hours exclude a tracked-iceberg assessment. Missing, nonfinite, or negative ages are unavailable. The policy uses ages at issue time, with forecast lead reported separately. The configured cutoffs are unchanged.

## Matched synthetic design

Twelve stress cases cover fresh control, review-age SIC and iceberg observations, a localized observation gap, a cross-corridor observation barrier, unknown SIC age across the same barrier, excluded SIC and iceberg ages, unknown iceberg age, a complete numerical gap, a partial numerical patch, and high SIC member disagreement. Both existing vessel profiles use the balanced objective in the Weddell fixture. Forecasts use the same 24 coupled members for B2 and B3 within each case. The review, age, and observation-mask interventions preserve member severity. Numerical interventions deliberately change numerical support or spread. Every selected route is scored on the same 24 reserved simulated realizations, with forecast fit blocks 48–71 and evaluation blocks 72–95. Abstentions have no exposure value.

B2 disables the observation-evidence gate for the controlled comparison. Both policies enforce the same numerical, vessel and geographic limits. A B2 schedule counts as evidence-ineligible when its fixed timed samples fail the B3 eligibility check. Each result records the actual schedule, exclusion reasons, public forecast metrics and per-realization exposure when available. The denominator for the main rate is all 24 case/vessel runs per policy.

## Results

| Outcome | B2 hazard-only | B3 evidence-aware |
|---|---:|---:|
| Selected routes | 22/24 | 12/24 |
| Evidence-ineligible selections | 12/24 (50.0%) | 0/24 (0.0%) |
| Evidence-ineligible among selections | 12/22 (54.5%) | 0/12 (0.0%) |
| Abstentions | 2/24 (8.3%) | 12/24 (50.0%) |

Both policies abstained at the complete numerical barrier. Both avoided the partial numerical patch even though a point frequency remained available from 18 of 24 members. The localized observation gap caused a detour for both B3 vessels. The region-wide or cross-corridor excluded evidence caused ten B3-only abstentions.

Both policies offered a route in 12 matched case/vessel pairs. Ten schedules were identical. Both detours increased mean realized exposure, by 0.145 severity-hours for the research vessel and 0.131 for the ice-capable vessel. Realized CVaR at 90% increased by 0.246 and 0.228 severity-hours, respectively. Across all joint selections, mean paired differences were +0.023 in mean exposure and +0.040 in CVaR. Every selected schedule passed the simulated realization constraints, including the schedules selected with excluded evidence.

In controlled replanning, new review-age warnings triggered a review with zero change in expected or tail exposure. The existing route was retained for both vessels. A localized observation gap made the old corridor ineligible and both switched. The cross-corridor gap and the unavailable iceberg age made both abstain. Exposure deltas were unavailable when the old corridor could no longer be assessed under the strict policy.

These are outcomes on an intentionally constructed synthetic stress matrix, with equal weight per case and vessel. The observed reduction in unsupported selection quantifies the policy's decision behavior. The sample establishes neither an operational abstention rate nor an exposure or safety benefit. The available historical route experiments are SIC-only and lack verified matched issue-time iceberg observations.

## Reproduction

```sh
python -m scripts.evaluate_evidence_routing
python -m scripts.evaluate_evidence_routing --output /tmp/polaris-phase5-repeat
cmp data/evaluation/phase5/evidence_ablation.json /tmp/polaris-phase5-repeat/evidence_ablation.json
```

The output records the issue time, departure, fit/test blocks, configuration, source fingerprints, and raw case results. [Versioned configuration](../configs/evidence_routing.json) · [Evidence JSON](../data/evaluation/phase5/evidence_ablation.json)
