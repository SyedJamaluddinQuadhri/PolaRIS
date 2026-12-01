# Scientific validation protocol for historical Antarctic navigation data

The supplemental C1 experiment registered at `31e4eba` uses separate forecast and truth seed streams, five dependence regimes, and a route menu frozen at `a1e250d`. Its primary contrast is strong-regime B1 minus B2 realized severity-hours at the episode level. The historical contrast defined below retains its original direction. December 3 remains independently reserved. [Controlled simulation design](C1_CONTROLLED_COUPLING_EXPERIMENT.md) · [Statistical evaluation](C1_STATISTICAL_EVALUATION.md)

**Eligibility decision, 24 November 2026.** The retained archives support issue-time SIC forecast verification, a small SIC-only route replay, and a separate prescribed-forcing drift hindcast. They supply **zero issue-time cases for a historical joint sea-ice and iceberg navigation experiment**. Even before checking publication or vessel reachability, the 2026 archive has zero same-berg origin–target day pairs at 24, 48 or 72 hours. The next feasible experiment is a descriptive SIC-only evidence-policy comparison on frozen issues and corridors.

The issue ledger contains 71 UTC timestamps, with a separate decision column per corridor and objective. The summary also contains a 55-day 2023 origin ledger. Those origins have calendar dates only. [2026 eligibility table](../data/evaluation/scientific_validation/historical_issues.csv) · [Counts, source hashes and 2023 ledger](../data/evaluation/scientific_validation/eligibility_summary.json)

## Data and observed overlap

All counts are for the retained eastern Antarctic Peninsula/Weddell study window. The shared analysis grid is EPSG:3031, 32 rows by 44 columns at 25 km, extending from −2,575,000 to −1,500,000 m eastings and 950,000 to 1,725,000 m northings. SIC is nearest-sampled from EPSG:3412 with the repository QA and land/coast/lake masks. Iceberg longitude/latitude is projected before matching. Colocation requires an in-domain coordinate, the exact UTC observation day and a valid nearest water cell. A grid-cell match alone cannot establish clearance around an iceberg.

| Period | Source and evidence retained | Eligibility |
|---|---|---|
| 1 Aug–15 Oct 2023 | NOAA/NSIDC final G02202 v6, 76 daily SIC grids | Reprocessed after the study. Usable for observation-date comparisons. |
| Same 76 days | USNIC original-report flags in BYU consolidated v8, 47 fixes on 9 bergs. ASCAT-series original flags, 95 fixes on 7 bergs | All 47 and 95 fix-days respectively have colocated SIC, wind and current. Fifteen supported berg-days appear in both sources. All 142 records lack original publication times. |
| Same 76 days | ERA5 10 m east/north winds and GLORYS12V1 near-surface east/north currents in m/s; same projected cells and native forcing dates | Reanalysis including later forcing, available only for prescribed hindcasts. Unknown release times. The reserved forcing slots in the original SIC feature cube are empty. |
| 18 Aug–4 Nov 2026 | NOAA/NSIDC G10016 v4, 79 retained near-real-time SIC grids and a static surface mask | Issue-gated replay. The static mask's retained modification time is 9 Oct 2025, before this window. |
| Same 2026 window | 11 dated USNIC report snapshots, 22 distinct regional berg-days across D33A and D33D | All 22 colocate with valid same-day SIC. No snapshot has a retained HTTP modification time. Observation dates and report filenames do not establish detection or publication to the hour. |
| 13 midnight test issues in Oct 2026 | Prior-cycle NOAA GFS atmosphere and RTOFS ocean forecast objects at 24/48/72 h | Release metadata support 39/39 GFS and 36/39 RTOFS objects. The three late RTOFS objects concern 28 Oct. No decoded regional wind/current arrays, masks or field-value checks. The 14:00 valid times were outside this object audit. |

The 2023 and 2026 windows do not intersect. Transferring a 2023 reanalysis field or track into a 2026 case would create a synthetic combination. The inventory contains no independent ship passage, manoeuvre, incident or clearance observations. Source URLs, products, units, checksums and source limitations are recorded in the repository. [Source inventory](sources.md) · [Operational metadata audit](../data/archive/operational_archive_audit.json) · [Prescribed forcing manifest](../data/archive/prescribed_forcing.manifest.json)

## Decision clocks and eligibility gates

1. **Cut off inputs at issue.** Choose the newest SIC grid whose coverage end, product creation time and retained HTTP Last-Modified are all at or before the issue. Verify the source and cube timestamps, digests, static mask and selected vintage. Late backfills remain unavailable until released. Original server uptime is unknown.
2. **Reserve future labels.** SIC targets are subsequent UTC daily observations on the 24/72/168 h target dates. Intersect valid input and label water pixels. The CSV records target day, release, and common-cell count per horizon. At 14:00 these are daily labels covering the target clock time, not instantaneous observations. Route verification uses observed SIC at the original scheduled path times. Its departure-day daily mean may include hours before departure and is used only for retrospective scoring.
3. **Check forecasts and track identity.** For issued forcing, verify the cycle, release and exact valid time at the requested lead, then require decoded variables, correct units and spatial support along the route before joint use. For drift, require an identified origin and velocity-initializing prior fix with verified availability, plus an independent later observed fix of the same berg at the target. Apply the existing prior-fix gap and QA rules. A dated target cannot initialize an earlier issue. Deduplicate repeated snapshots by berg and date. Do not interpolate short-lead truth from weekly reports.
4. **Check route eligibility at issue.** Preserve the ice-capable vessel, 0.87 SIC limit, geographic masks, two-hour graph, 72-hour horizon and strict evidence policy. SIC older than 24 h requires review and older than 120 h is excluded. The analogous iceberg limits are 48 and 96 h when iceberg assessment is enabled. Route feasibility uses the issued field. Later path observations determine verification coverage separately. The archived historical route configuration assesses SIC only.
5. **Count comparable decisions.** For a joint C1 comparison require coherent issued inputs, a feasible decision comparison on a common issue/vessel/corridor, and independent truth with spatial and temporal coverage for both alternatives. For C2 include abstentions in the denominator. An unavailable outcome stays missing. Neither a model member nor an objective rerun supplies an independent observation.

### What passes the gates

| Historical comparison | Unit and count | Interpretation |
|---|---:|---|
| 2026 SIC forecast verification at midnight | 24/32 train, 13/13 calibration and 13/13 test issues with an admissible input and some matched pixels, at each of 24/72/168 h | The test has 1,129 matched pixels per issue, 14,677 pixel pairs per lead, and only 8 distinct input vintages. Forecast verification can include an input too old for a strict route. |
| 2026 midnight SIC route replay | 0/78 objective decisions, 13 dates × 3 corridors × 2 objectives | All input ages exceeded 120 h, including 8 issues exceeding it by one second. |
| 2026 14:00 SIC route replay | 14/78 decisions planned and verified, on 7/13 dates | Both objectives passed in the same training-selected control on 16–22 Oct. Both predefined corridors yielded 0/13 per objective. The last six dates were stale. Fourteen decisions represent seven paired issue dates. |
| 2026 potential date-only iceberg targets | A later fix fell on the target calendar day for 1, 2 and 2 of 13 dates at 24, 48 and 72 h respectively | At every lead there were zero same-berg origin–target day pairs anywhere in the retained inventory. The looser date-only census already rules out the prespecified exact-origin joint comparison. |
| 2023 colocation before split and drift QA | 57/49/43 same-berg scatterometer pairs at 24/48/72 h with valid SIC and both forcing vectors at both endpoints. USNIC-only has 0/0/0. | Includes overlapping target windows. Position reports have day precision. Spatial support at two endpoints alone cannot certify a route between them. |
| 2023 prescribed drift after prior-fix and forcing QA | Calibration endpoints 3/2/3; test endpoints 11/7/5 at 24/48/72 h | All also pass endpoint colocation. The 23 test endpoints come from 12 berg-date origins on 9 dates, two bergs (A23A, A76C), and four complete three-lead episodes. Calibration has five origins on one berg (A23A), also represented in test. |
| 2026 fully supported issue-time joint route cases | **0** | No independent joint episodes available for an effect estimate, confidence interval, power estimate or novelty claim. |

The 2026 ledger includes every archived midnight train/calibration/test issue and 13 additional training-release-aligned test clocks. Blank route cells in train/calibration mean no route experiment was scheduled there. Each populated route cell records the primary exclusion or verified SIC-only decision. Multiple reasons may coexist in the detailed route cases. The 2023 origin ledger records supported ASCAT origins and matching targets per day, plus surviving archived drift cases. Calendar dates are preserved without assigning fictitious departure times. [Per-route exclusions](historical_route_validation.md) · [Prescribed iceberg cases](../data/archive/prescribed_iceberg_cases.csv)

## Freeze the study before comparing outcomes

Use the existing chronological partitions. Table entries give the inclusive issue range followed by the last permitted target date. The seven-day target embargo is fixed by the longest SIC lead. Also gate labels by release time at the next fitting boundary.

| Archive | Train issues / last target | Calibration issues / last target | Test issues / last target |
|---|---|---|---|
| 2023 archival or prescribed | 1–31 Aug / 7 Sep | 8–19 Sep / 26 Sep | 27 Sep–8 Oct / 15 Oct |
| 2026 issued SIC | 18 Aug–18 Sep / 25 Sep | 26 Sep–8 Oct / 15 Oct | 16–28 Oct / 4 Nov |

Freeze any training fit at 26 Sep 2026 00:00 UTC and calibration at 16 Oct 00:00 UTC. After enforcing actual release cutoffs, eligible training labels number **24/23/19** and calibration labels **13/12/8** at 24/72/168 h. Earlier phases have already inspected these test windows. Use them for replication and descriptive results. For an independent confirmation, preregister a subsequent full season and geographic blocks before examining its outcomes, fit only on earlier released data, and reserve complete storms/track episodes across boundaries. A later archive must independently pass the same supply and coverage checks.

Keep all three current corridors, including abstentions. Outer Peninsula runs from grid [27,5] to [31,15]; Weddell crossing from [26,10] to [26,28]. The 350 km north–south control from [17,2] to [31,2] was chosen by the archived training-only open-water rule. Retain its minimum 80% training support, 300–400 km length rule and deterministic ordering. Use both original midnight and fixed 14:00 schedules; the latter was fit on 26 training releases. Freeze issue dates, geometry, vessel, clocks, freshness rules, labels, objective weights and exclusions before scoring. For a future multi-corridor study, select candidate corridors using only pre-test geography, training spatial support and training traffic/track coverage. Never drop a corridor because its test paths abstain. [Region config](../configs/region.json) · [Historical route selection code](../polaris/retrospective_routes.py)

## Hypotheses, baselines and analysis

| Experiment | Comparison and primary estimand | Secondary outcomes and eligibility |
|---|---|---|
| SIC forecasting | Compare the frozen issue-time SIC persistence and existing as-of interval methods at the same issue, lead and matched mask. Primary calibration endpoint is the paired per-issue interval-score difference at 72 h, 80% nominal. | Report MAE, RMSE, empirical coverage, absolute coverage error and mean interval width by horizon and SIC regime. The existing CNN comparison uses the 2023 archival split and must retain that label. |
| Iceberg drift | On the 2023 prescribed cases compare wind-plus-current drift with constant velocity using paired geodesic FDE in km at 48 h. Include position persistence and current-only baselines. | FDE at 24/72 h, ADE only on complete episodes, and empirical radial coverage/width from calibration. Report case and berg denominators. Stay descriptive on these two test bergs. |
| C1, future joint study | Hypothesis: preserving coupled scenario members changes realized route exposure relative to independently re-pairing whole iceberg tracks. Primary contrast is paired B2 minus B1 realized exposure on jointly verifiable balanced-route decisions. B0 is deterministic context. | Match marginal forecasts, forecast issue, UTC departure, vessel, candidate union, objective and verifying observations. Record feasibility, abstentions, path changes, forecast route-level CVaR₉₀, expected exposure and held-out exposure separately. Keep the configured tail-weight and permutation sensitivity analyses secondary. Requires eligible joint cases. |
| C2, SIC-only next study | Hypothesis: applying the evidence gate reduces selection of evidence-ineligible schedules on the same available physical forecast. Compare the existing B2 hazard-only and B3 strict policies with both clocks and all corridors. Primary contrast is the paired difference in unsupported selections per attempted decision. | Report abstention, review, route feasibility and unsupported selection among selected routes. Compare observed SIC exposure and ETA only for jointly selected, verifiable paths. Report the number excluded from that comparison. A policy-compliance gain alone establishes no reduction in real navigation harm. |

The configured C1 synthetic study uses 24 members, shared held-out realizations, two vessels, common candidates, and tail multipliers 0, 1 and 3. C2 uses shared synthetic physical fields with controlled evidence changes. Keep all simulator members, masked controls and realized synthetic environments in the synthetic results stratum. Missing historical iceberg, wind or current truth cannot be filled from that stratum. Historical deterministic SIC persistence has one scenario, so route CVaR there contains no additional empirical tail information. [C1 design](../configs/coupling_ablation.json) · [C2 design](../configs/evidence_routing.json)

**Inference.** Preserve within-issue method pairing. Average spatial pixels within each issue before inference, retaining the published pooled metrics for replication. Group overlapping target windows, shared input vintages, repeated schedules/corridors and common weather events in temporal blocks; keep repeated fixes of each berg together when testing drift. For a future adequately replicated study, estimate paired differences and 95% block-bootstrap intervals, with block length fixed from training dependence and at least the longest verification window. For a binary endpoint use a paired randomization test swapping method labels by independent block only if within-block exchangeability under the null is defensible. For continuous endpoints use a paired block permutation under the same assumption. Report effect sizes, number of blocks and discordant pairs. Apply Holm correction within each family of secondary horizon or sensitivity comparisons. Power the future primary test from independent training blocks and a prespecified practically meaningful effect; count whole episodes, not pixels, forecasts or ensemble draws.

With 13 adjacent test dates, seven route dates and two prescribed test bergs there is insufficient independent replication for these confirmatory tests. Report counts, paired differences, and coverage denominators descriptively. Report ties, ineligible issues and missing verification explicitly. A forecast proxy, daily mean SIC or date-matched iceberg endpoint cannot certify safety at two-hour route resolution.

## Reproduction

Run from the repository root with the project Python environment. The first command recomputes feasibility with the existing historical evaluator; the second builds the eligibility artifacts offline. The default route input for the second command is the frozen Phase 2 output.

```sh
python -m scripts.evaluate_nrt_routes --archive data/archive --output /tmp/polaris-validation1-routes
python -m scripts.audit_historical_eligibility --routes /tmp/polaris-validation1-routes
python -m scripts.audit_historical_eligibility --output /tmp/polaris-validation1-repeat
diff -rq /tmp/polaris-validation1-routes data/evaluation/phase2
diff -rq /tmp/polaris-validation1-repeat data/evaluation/scientific_validation
pytest -q tests/test_historical_eligibility.py tests/test_historical_route_diagnostics.py tests/test_forecast_calibration.py
pytest -q
ruff check .
mypy polaris scripts/audit_historical_eligibility.py --ignore-missing-imports
```

Verification on the working tree based on Git revision `4533dc89726f6a64d268a2247e9b00d29016540e` used `/workspace/work/venv/bin` for the Python commands. Both directory comparisons above were byte-identical. The focused suite passed 19 tests and the full suite passed 110, with one upstream Starlette TestClient deprecation warning. Ruff and mypy passed; mypy checked 26 source files. A byte comparison against the previous route-optimization ZIP found no differences in its 153 project files. This phase added the protocol, census code, tests and two new census outputs.

The next experiment can quantify the coverage/abstention trade-off of the two SIC-only evidence policies. Preserve every attempted issue and score only separately observable outcomes. Joint Antarctic route comparisons require timed, released track inputs, matched later fixes, decoded issue-available wind/current fields and more independent episodes.

## Regional pair census amendment, 29 November 2026

Screen every retained track with valid regional coordinates against the unchanged EPSG:3031 navigation bounds. Group by archive ID and calendar day. Enumerate all date separations of one, two or three days, retaining source and sensor alternatives. For geographic description only, tag fixes within 12.5 km of each finite straight segment between the three pre-existing corridor endpoint pairs. This half-cell screen identifies proximity. It does not establish that an iceberg crossed an optimized vessel path.

Report original-position date pairs separately from exact-hour hindcast and issue-time cases. Retrospective timed verification requires original endpoints with exact matching UTC elapsed time. Strict replay additionally requires an eligible issue-time origin release and the existing scientific and environmental checks. A daily image composite, interpolation, assumed midnight or later bulletin cannot establish these clocks. For nonoverlap counts, sort intervals per ID by end date and greedily retain the earliest finishing interval whose start follows the previous end. Date-based pairs are candidate material for retrospective study only. The existing prescribed-forcing benchmark keeps its original label. No fitting or corridor selection used these pair counts. The independent 3 December reservation is unchanged. [Census and scope](iceberg_telemetry.md#frozen-region-observation-census-29-november-2026)

## Environmental matching, 29 November 2026

Checkpoint `d44eb6f` registered a separate retrospective development-only endpoint coverage diagnostic. Use the existing training issue dates, native quality flags, a complete pair of geographic vector components and both endpoints for counting. Preserve date-only telemetry as date-only. Never use reanalysis, the later final SIC vintage or a forecast initialization clock as proof of decision-time availability. Numerical endpoint coverage and exact-hour eligibility are reported separately. Direct native-grid SIC resampling is a sensitivity analysis on the identical positions. The joint route experiment remains blocked. [Selection, counts and limitations](ENVIRONMENTAL_DATA_ACQUISITION.md)

## Scientific Validation Phase 3 · Historical forecast verification

Registration `5d511cf` fixed November 16–22 midnight UTC issue dates, horizons, interval levels, the primary paired contrast and blocking rule before fetching the forward targets. The October issues remain a previously examined replication set. December 3 remains independently reserved.

- **STRICT HISTORICAL REPLAY** uses the Weddell G10016 retained vintage with the latest completed measurement window released at each issue. A missing target day excludes that case. Match the daily composite on the exact target date and require release by the evaluation cutoff. Apply the same water, QA and interpolation masks to every competitor. Use calibration labels released by October 16 at 00 UTC. Classify regimes from the input SIC at 0.15 and 0.80.
- **RETROSPECTIVE HINDCAST** uses a frozen CNN checkpoint and persistence on the same 2023 final-product test cells. Keep the exploratory date-spaced iceberg distances and validation-fitted radial regions in their own tables. Only genuine time-qualified observations may enter exact forecast-horizon drift metrics.
- **SYNTHETIC / SIMULATION** scores the existing 24-member SIC distribution on its separate configured simulator blocks. Report empirical CRPS here. Historical interval endpoints alone leave the full predictive distribution unidentified.
- The primary 72 h, 80% comparison uses mean interval score and reports coverage and width on exactly the same cases. Grid-cell counts describe spatial coverage. Seven consecutive November issues give one calendar block, insufficient for event-based confidence bounds. Freeze any multi-season replication before inspecting its targets.

[Historical forecast verification](HISTORICAL_FORECAST_VERIFICATION.md) · [Calibration results](FORECAST_CALIBRATION_EVALUATION.md)

## Phase 4A seasonal SIC comparison

The second seasonal holdout uses registration `2ad3c49` and frozen fit `33eb4b3`. Retain the scheduled dates after a 404 and mask the missing grid. Count only paired valid observations and report per-regime support by window. The December 3 reservation remains outside this experiment. [Multi-season validation](MULTISEASON_SIC_VALIDATION.md)

Registration `f6dce4d` fixes eight observation-date windows, the common mask, the interval-score selection rule and temporal blocking. The calibration-only selection was sealed at `b55d597`. Final-product results carry the RETROSPECTIVE HINDCAST label. December 3 remains independently reserved. [Protocol and results](MULTISEASON_SIC_EVALUATION.md)

## Independent C2 observation-gap episodes

Registration `6304d85` and development checkpoint `7786b77` govern the matched-menu C2 comparison. Stratify bootstrap resampling by degradation regime, retain abstentions, compare identical accepted cases, and keep hypothetical decision cost distinct from realized severity. Do not treat source-quality compliance or simulated feasibility as Antarctic safety validation. December 3 remains independently reserved. [C2 protocol and results](C2_EVIDENCE_AWARE_VALIDATION.md)

## Phase 6 sequential navigation

Registration `abe6788` and the development lock at `426c733` govern the paired waypoint experiment. Gate forecast cycles by release time, condition each decision on current known state, score executed segments against separate truth, and resample whole voyages within registered strata. Preserve incomplete voyages with their fixed remaining-cost penalty. December 3 remains independently reserved. [Sequential protocol](DYNAMIC_REPLANNING_VALIDATION.md)

## Phase 7 observation acquisition

Registration `03ebee7`, common evidence-gate clarification `0134aeb` and development lock `fd433de` define a separate synthetic sequential study. Preserve request, measurement, release and decision clocks. Count fulfilled and erased requests in cost, retain incomplete voyages, and bootstrap paired independent voyages within each registered family. Historical joint eligibility remains zero, and December 3 remains reserved. [VOI method](VOI_DECISION_THEORY.md) · [Paired results](VOI_CONTROLLED_VALIDATION.md)

## Phase 8 paired system evaluation

Registration f512d0c fixed the research vessel, 60 fresh worlds, eleven variants, inherited Phase 6 and 7 settings, complete-voyage proxy loss and episode-stratified bootstrap. S0 minus S5 is the confirmatory contrast. Stratum-specific tails, alternative component settings and the ice-capable vessel are descriptive. The latter reuses the same worlds. Separate historical comparisons use the original masks, windows and vintage rules. The December 3 reservation remains intact. [Methods and results](PHASE8_END_TO_END_VALIDATION.md)

## Phase 9 demonstration display

Phase 9 visualizes frozen Phase 8 episodes with their recorded release clocks, decisions and outcomes. The demo selector provides examples of both successful and incomplete voyages. Selected examples are for explanation. Scientific comparisons use the full preregistered population. Windows and source boundaries, including the December 3 reservation, retain their original roles. [Demonstration scenarios](PHASE9_DEMO_SCENARIOS.md)
