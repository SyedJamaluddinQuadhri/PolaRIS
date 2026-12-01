# Controlled validation of observation value

**SYNTHETIC / CONTROLLED SIMULATION**

Phase 6 at `1856127` reproduced the 184 registered voyages and handled initial outages and signaled timeouts. Fixed routing had the lowest mean simulated loss, tied with hazard-triggered routing. Periodic review completed one additional voyage and had lower tail loss. Hysteresis with the evidence gate raised mean loss by 0.560 severity-hour equivalents versus the fixed route. This study uses the periodic review cadence with a strict evidence gate for all six policies, so acquisition effects are separated from differences in navigation or evidence policy. [Phase 6 results](SEQUENTIAL_NAVIGATION_EVALUATION.md)

Register `03ebee7` and clarification `0134aeb` froze the fifteen strata, observation mechanisms, budget, seeds and loss. Checkpoint `fd433de` fixed the heuristic thresholds on 30 separate development voyages, with normalized spread 0.15 and projected severity-hours 4. Scoring used eight independent voyages per stratum, or 120 paired voyages. Phase 5 support requirements carry forward, including the limitations of unresolved conflicts and missing forcing lineage. Phase 4A left operational SIC calibration unestablished, Phase 4B confidence intervals included zero for the primary loss contrast, and the routing reference gaps remain applicable. [Registration](../configs/phase7_voi.json) · [Phase 5 results](C2_EVIDENCE_AWARE_VALIDATION.md) · [Phase 4B results](C1_STATISTICAL_EVALUATION.md)

| Policy | Requests | No request | Completed | Mean voyage loss with acquisition | V0 minus policy, paired 95% interval |
|---|---:|---:|---:|---:|---|
| V0 no query | 0/120 | 120/120 | 113/120 | 6.377 | 0 |
| V1 fixed SIC | 112/120 | 8/120 | 113/120 | 7.202 | −0.826 [−0.902, −0.746] |
| V2 uncertainty | 112/120 | 8/120 | 113/120 | 6.980 | −0.604 [−0.666, −0.541] |
| V3 hazard | 32/120 | 88/120 | 113/120 | 6.632 | −0.255 [−0.308, −0.203] |
| V4 delay-agnostic VOI | 16/120 | 104/120 | 113/120 | 6.763 | −0.386 [−0.433, −0.327] |
| V5 delay-aware VOI | 16/120 | 104/120 | 113/120 | 6.763 | −0.386 [−0.433, −0.326] |

All paired medians were zero except V1 (−0.754) and V2 (−0.660). V5 had zero improved, 16 worsened and 104 tied voyages. The paired bootstrap sampled whole voyages within each family, with 5,000 draws. V5 saved requests and loss versus V2 and V1, while V0 and the hazard heuristic had lower mean loss. V4 and V5 chose the same observation in every episode. Their intervals differ slightly because each comparison uses a separate bootstrap draw sequence. No-request frequency describes a policy choice. Counterfactual optimality over every possible request is unverified.

## Estimated versus realized value

V5 requested eight SIC and eight iceberg updates, only in the respective missing-evidence families. Pure fixed-action EVSI averaged zero to numerical tolerance for these choices. The model's mean gross restoration value was 2.702, estimated hold cost was 0.557, and mean estimated delay-adjusted net value was +1.957. Fifteen usable requests released an evidence-supported suffix and advanced movement on the previous geometry. One response was erased. Waiting fell by 1.875 h on average among the 16 request voyages, but those voyages accumulated more exposure. V5 did not increase completion. This gap reflects the bounded expected-loss surrogate, which treats an unresolved suffix as incomplete and omits the value of routine later updates and their effects on exposure timing.

The study provides no robust benefit from adaptive acquisition. Historical controlled route eligibility remains zero. December 3 remains independently reserved.

[Episode results](../data/evaluation/scientific_validation/observation_acquisition/results.json) · [Acquisition sensitivity](OBSERVATION_ACQUISITION_EVALUATION.md)
