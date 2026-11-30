# C2 evidence and operational robustness

## Implementation audit before experiment

The numerical hazard model integrates member severity. Both policies enforce forecast support, land, vessel SIC limits, and iceberg clearance. Strict routing additionally checks observed SIC and source ages at the occupied and clearance cells. Evidence warnings propagate to selected routes. Review changes the warning and can trigger replanning, while exclusion changes feasibility. There is no additive evidence penalty in the routing objective. An empty strict route set already produces abstention. B4 is the status and observation-request behavior of the B3 policy, with the same coverage.

SIC review and exclusion start strictly above 24 h and 120 h. Iceberg review and exclusion start strictly above 48 h and 96 h. Unknown and future ages are excluded. These ages refer to the issue clock. Historical selection checks release and observation validity before use. Phase 3 screening masks flagged weather-filtered and interpolated SIC. Downstream policy receives the resulting mask. Unknown evidence and finite conditional hazard remain distinct. Partial ensemble support may permit a point estimate while the graph rejects the route.

The previous ablation searches separately for each policy and diagnoses unsupported routes by replaying the strict graph. That design mixes candidate generation effects with eligibility. The new experiment uses a single fixed menu and independently audits observation lineage on each schedule. Production has no general inter-source conflict gate and no separate forcing-publication gate. These are tested as limitations using fixed forecast numbers when only metadata are degraded. Missing numerical forcing is a separate intervention. Current route computation works on a supplied snapshot. A concurrent feed update is an issue-boundary/replanning case, with live feed concurrency outside this experiment.

The Phase 4B ledger contains 240 synthetic episodes and the strong-regime comparison changed five of 48 routes with a confidence interval spanning zero. The Phase 4A selected symmetric calibration has unresolved issue-time reliability. Strict joint historical eligibility is zero. [C1 statistics](C1_STATISTICAL_EVALUATION.md) · [Phase 4A](MULTISEASON_SIC_VALIDATION.md)

## Observed dispositions

B3 gave 57 normal recommendations and 112 with caution. It requested updated evidence in 151 cases where physically feasible menu routes existed and the observation gate excluded them. In 16 cases a numerical wind field was missing, both policies returned no forecast-feasible menu route and recorded `FORECAST_FORCING_UNAVAILABLE`. This reason identifies forecast support as the limiting condition. The simulation adapter excluded malformed, timezone-naive and late-release timestamps, and recorded the original input values.

An independent retrospective metadata audit checked 71 archived issue rows. It verified recorded ages and availability clocks, finding 58 SIC ages beyond 120 h, seven in the review band and six unavailable. Some rows share input vintages or issue days. This verifies archived clock handling. Strict joint historical eligibility remains zero. [Historical issue ledger](../data/evaluation/scientific_validation/historical_issues.csv)

The rerun of the original controlled update tests retained routes on review-age updates, switched after a localized gap, and abstained after a full evidence barrier or unavailable iceberg age. The same pattern held for both vessels. These are snapshot-to-snapshot simulations. A live asynchronous loss during a solve, late update delivery, operational source conflict adjudication, and verified historical improvements remain to be evaluated.
