# PolaRIS implementation status

## Scientific validation Phase 7 · Observation acquisition · 1 December 2026

Registered at `03ebee7`, clarified the common evidence gate at `0134aeb`, and froze development at `fd433de`. On 120 held-out paired synthetic voyages, V0 minus V5 loss was −0.3860 with a 95% paired interval of −0.4330 to −0.3262. V5 requested 16 updates and 15 released a supported continuation, but every request voyage had higher total loss than its no-query pair. All policies completed 113 voyages. Exact posterior integration and synthetic replay were added to the sequential simulator. [Results](VOI_CONTROLLED_VALIDATION.md) · [Decision theory](VOI_DECISION_THEORY.md)

Ran the development and held-out acquisition scripts twice and matched both scientific JSON artifacts byte-for-byte. The earlier `python -m scripts.evaluate_voi_ablation --output /tmp/phase7-legacy` succeeded. Full `pytest -q` passed 184 tests with five existing dependency deprecation warnings and no skips. `ruff check .` passed. Mypy passed on 31 source files with its default untyped-body notes. Previous frozen Phase 6 and C2 result files were verified unchanged. [Commands and limitations](VOI_OPERATIONAL_ROBUSTNESS.md)

Historical joint eligibility remains zero and December 3 remains reserved. The recommended Phase 8 integrated test should explicitly model routine future releases in the acquisition comparison and use a mock observation service to verify no-query, outage and delivery behavior.

## Scientific validation Phase 6 · Sequential replanning · 30 November 2026

On 1 December, verified the published `4fbee0a` baseline and added startup recovery and timeout regression coverage. A voyage holds while its first forecast is unavailable and handles a search-raised timeout at its current waypoint. The rank cache now includes the destination. Ran the documented development and held-out commands with `--output /tmp/phase6-verification`. Both scientific JSON files matched the registered artifacts byte-for-byte. The full suite passed 178 tests with five existing warnings and no skips, and the focused suite passed 62 with one existing warning. Ruff and mypy passed. [Operational robustness](REPLANNING_OPERATIONAL_ROBUSTNESS.md)

Registered at `abe6788` and froze the development choice at `426c733`. Across 184 held-out voyages, R4 increased mean cumulative proxy loss by 0.55993 versus R0, with a paired 95% interval for R0 minus R4 of −0.63207 to −0.49633. Completion and violations tied. R1 completed one more voyage at slightly higher mean loss. The main R4 cost came from evidence waits. [Paired statistics](SEQUENTIAL_NAVIGATION_EVALUATION.md)

Added a waypoint simulator and a synthetic replay API. Offline replay reproduced the development and held-out scientific artifacts byte-for-byte. The full suite passed 176 tests with five existing dependency deprecation warnings and no skips. The focused suite passed 60 tests. Ruff and mypy passed on the documented commands. Mypy noted that it skips untyped bodies by default. The nine-grid benchmark's message against the older pre-refinement Phase 5 archive reads false. Scientific fixture values match the Phase 4B benchmark exactly outside timing. The shifted-origin check found a 0.4773% maximum gap for physical search and floating-point ties for strict search. [Commands and benchmark](DYNAMIC_REPLANNING_VALIDATION.md)

The replay shows evidence, forecast outage and timeout dispositions. Timeouts use the registered simulator delay proxy. Live search cancellation and verified Antarctic voyages remain outside the evidence. Phase 7 should preregister an observation-acquisition experiment with explicit update costs and independent truth. December 3 remains reserved. [Operational robustness](REPLANNING_OPERATIONAL_ROBUSTNESS.md)

## Scientific validation Phase 5 · C2 evidence-aware routing · 30 November 2026

Registered the shared-menu episode experiment at `6304d85` and froze the development choice at `7786b77`. B3 and its explanatory B4 disposition reduced unsupported selections from 215/336 to 64/336 and reduced recommendations from 320/336 to 169/336. All 169 paired accepted routes were identical. Equal-coverage rankings favored B3 at some coverage levels and B2 at the highest common coverage. Backup age gates exposed additional coverage or eligibility tradeoffs. [Validation and reproduction](C2_EVIDENCE_AWARE_VALIDATION.md) · [Risk–coverage results](C2_RISK_COVERAGE_EVALUATION.md)

The retrospective audit verified 71 historical clock records. Strict joint eligibility remains zero. The two new exact-routing checks showed no feasibility discrepancy and a larger maximum approximation gap under an evidence mask. The production router remains unchanged. Six regression cases cover metadata timing, matched decisions, missingness, and abstention bookkeeping. Full suite 169 passed with five existing dependency warnings, focused suite 60 passed, Ruff and mypy passed, and the scientific outputs reproduced byte-for-byte. [Evidence and robustness audit](C2_OPERATIONAL_ROBUSTNESS.md)

For Phase 6, preregister dynamic replanning with observation arrival, expiry, and loss using immutable issue snapshots. Compare retaining, rerouting, and requesting updates under explicit delay costs. Track forecast infeasibility, missing evidence, and verification feasibility separately.

## Scientific validation Phase 4B · Independent paired simulation episodes · 30 November 2026

Registered five dependence settings at `31e4eba` and froze four development route menus at `a1e250d`. Ran 240 independent evaluation episodes, each with 24 forecast members and independent truth. Exact marginal checks cover the entire SIC fields and joint wind–current–iceberg bundles. The strong-dependence reference changed five of 48 timed routes. Mean B1 minus B2 realized loss was +0.003482 severity-hours with a 95% paired interval of −0.000992 to +0.011788. Realized CVaR was identical. Results varied with dependence strength, spread and the tail objective. [Experiment](C1_CONTROLLED_COUPLING_EXPERIMENT.md) · [Statistical report](C1_STATISTICAL_EVALUATION.md)

Executed `python -m scripts.evaluate_c1_controlled`, repeated it with `--output /tmp/polaris-c1-repeat`, regenerated the candidate menu with `--freeze-menu --output /tmp/polaris-c1-menu`, and compared both scientific outputs byte-for-byte with `cmp`. Ran `python -m scripts.benchmark_route_optimization --output /tmp/polaris-c1-exact.json`. The search matched 30/32 feasible exact objectives with a 17.44% maximum gap. All 36 feasibility decisions and all archived post-optimization fixture outputs matched. The experimental reranking uses one shared feasible menu with independent complete-route CVaR checks.

`pytest -q tests/test_c1_controlled.py tests/test_coupling_ablation.py tests/test_evidence_routing.py tests/test_engine_regressions.py tests/test_science.py` passed 62 tests. The full `pytest -q` run passed 163 with five existing dependency deprecation warnings. The first runs detected an overly strict test assertion for integrated drift. The revised test checks the size of the registered forcing effect and the direction of the weaker displacement response. The experiment and frozen results were unchanged. `ruff check .` passed. `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/evaluate_c1_controlled.py` passed on 29 files.

Phase 4A's symmetric fit received no new operational endorsement. Strict historical joint eligibility remains zero. For Phase 5, extend the C2 stress tests with independently drawn, preregistered observation gaps and report abstention, replanning and paired exposure on the same route menus. Preserve the December 3 reservation.

## Scientific validation Phase 4A extension · 30 November 2026

Verified that the checkout descends from `cfb6fc2` and that Phase 3 result files match that checkpoint. Registered four additional seasonal windows at `2ad3c49` and froze calibration at `33eb4b3`. The existing symmetric method won selection. The asymmetric secondary comparison gave narrower intervals and better aggregate scores at all horizons while mixed-ice undercoverage worsened. Persistence beat the frozen CNN on MAE and RMSE at all horizons in this extension. [Multi-season validation](MULTISEASON_SIC_VALIDATION.md)

Added an evaluation script, per-regime machine-readable scores, 43 archived regional SIC grids across four bundles with source manifests, and three regression tests. Acquisition with `python -m scripts.extend_multiseason_sic evaluation --acquire` initially stopped on HTTP 404 for 9 August 2026. The retry retained the frozen calendar and masked the unavailable target, with seven available origins at 168 h. Offline calibration and evaluation reproduced the fit and result JSON byte-for-byte. The full `pytest -q` suite passed 159 tests with five existing dependency deprecation warnings. `ruff check .` passed and mypy passed on 30 files using the command in the report.

The completed Phase 4B controlled runs below remain synthetic mechanism evidence. The seasonal extension adds no basis for operational route-risk calibration or historical joint validation. The next experiment is preregistered multi-season issue-time SIC replay with verified releases and enough mixed-ice support. December 3 remains reserved.

## Scientific validation Phase 4B · Controlled synthetic coupling · 30 November 2026

### Phase completed

Executed the registered 24-member permutation control and a separate 12-member composition sensitivity experiment. [Paired results and interpretation](CONTROLLED_COUPLING_REPLICATION.md)

### Root cause

At 24 members, the generator samples its entire fitting pool without replacement. Seed changes can alter independent pairings but leave the coupled empirical distribution invariant. At 12 members the seeds select different subsets.

### Code changes

Added two versioned replication configurations, a runner reusing the existing C1 ablation, a composition regression test and four full output reports. Forecasting, hazard, evidence and routing code remain at the verified baseline.

### Verification

Ran `python -m scripts.replicate_coupling` and `python -m scripts.replicate_coupling --subset`. Each produced two reports with 72 matched comparisons per report. Confirmed exact marginal preservation in every recorded pairing. `pytest -q tests/test_coupling_ablation.py` passed four tests. Final `pytest -q` passed 156 tests in 50.08 s with five dependency deprecation warnings. `ruff check .` passed. `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/multiseason_sic.py scripts/replicate_coupling.py scripts/diagnose_compact_sic.py` passed on 31 files.

### Scientific implications

At 24 members both seeds gave 71 ties and one lower realized exposure for B2. At 12 members one seed gave 72 ties; the other gave 69 ties, two lower and one higher B2 exposure. Route changes concentrated at the highest tail-risk weight.

### Remaining issues

The comparisons share 24 simulated truths. Historical C1 route verification remains blocked by absent exact joint cases. The retrospective multi-season SIC results do not address operational input latency.

### Next priority

Preregister a bounded multi-season as-issued SIC archive study. Verify release availability and input age before opening verification targets; retain the December 3 reservation.

## Scientific validation Phase 4A · Multi-season SIC verification · 30 November 2026

### Phase completed

Started at `cfb6fc2`. Registered the partitions, QA, estimators and selection rule at `f6dce4d`. Locked the fit at `b55d597` before acquiring any outcomes for the four test windows. Scored the selected policy once and checkpointed results at `62ed41a`. [Scientific report](MULTISEASON_SIC_EVALUATION.md)

### Root cause

The prior 72 h compact-ice calibration sample had 9,683 exact zeros in 11,487 residuals. Eleven of twelve issue-level 80th percentiles were zero. The two-stage estimator exactly reproduced the zero radius.

### Code changes

Added a seasonal registration, staged acquisition and evaluation script, retrospective regional arrays, source manifests, per-window metrics and tests. Added an offline diagnostic for the original compact-ice fit. Extended the scientific protocol. The original November artifacts are preserved.

### Verification

From the repository root with `/workspace/work/venv/bin` on PATH:

| Command | Outcome |
|---|---|
| `python -m scripts.multiseason_sic calibration --acquire` | Acquired four calibration windows and selected baseline on four tied folds. |
| `python -m scripts.multiseason_sic evaluation --acquire` | Acquired four held-out windows and scored 24 window/model/horizon combinations. Both partitions together used 88 source files, 32,669,454 bytes. |
| `python -m scripts.diagnose_compact_sic` | Reproduced 72 h compact radius zero from archived calibration vintages. |
| `pytest -q tests/test_multiseason_sic.py` | 4 passed in 1.80 s. |
| `pytest -q` | 155 passed in 34.95 s before the supplementary synthetic control; five dependency warnings. |
| `git diff --exit-code cfb6fc2 -- polaris data/evaluation/scientific_validation/forecast_verification configs/coupling_ablation.json` | Exit 0. |

### Scientific implications

Persistence beat the frozen CNN on MAE at 24, 72 and 168 h. Both methods exceeded 80% coverage on the equal-window aggregate. The candidate floor added no calibration-fold benefit. The four retrospective evaluation blocks cannot establish that the strict November calibration has improved.

### Remaining issues

Eight test origins are nested in four seasonal windows. Independent storm count is unknown. Final-product availability and sensor transition limit interpretation. No historical CRPS or joint route validation is supported. December 3 remains reserved.

### Next priority

Execute controlled C1 pairing comparisons against common held-out simulation truths.

## Scientific validation Phase 3 · Historical forecast verification · 30 November 2026

### Phase completed

Froze the SIC forward evaluation in `5d511cf` and committed the offline inputs, case outputs, scoring code and reports at `8b861ac`. [Forecast verification](HISTORICAL_FORECAST_VERIFICATION.md) · [Calibration](FORECAST_CALIBRATION_EVALUATION.md)

### Root cause

The fitted 80% regime intervals collapse to zero width in compact ice on this holdout. Their 72 h coverage was 48.3% there, and compact ice accounted for 5,721 of 6,228 scored cells. Separate iceberg verification is blocked by missing measurement clocks and initial release evidence.

### Code changes

Added a versioned configuration, SIC vintage acquisition and QA masking, a forecast verifier, a report renderer and five regression tests. Extended the protocol. The forecast verification directory contains the November HTTP manifest, source hashes, retained regional arrays, fits, scored predictions, per-issue table and geodesic endpoint results. Used the existing calibration, CNN and integration implementations.

### Verification

Executed from the repository root with `/workspace/work/venv/bin` on PATH.

| Command | Result |
|---|---|
| `python -m scripts.prepare_verification_sic` | 103 daily vintages. Thirteen November files acquired (5,021,453 bytes). The 29 November target was unavailable. Rebuilt from the retained vintages. |
| `python -m scripts.evaluate_forecast_calibration --output /tmp/phase3-old-cal` | Reproduced the original 80% coverage of 48.8%, 55.0% and 65.1% under its original QA rule. |
| `python -m scripts.verify_historical_forecasts` | Scored six strict SIC period/horizon combinations, retrospective diagnostics and separate simulation scores. |
| `python -m scripts.verify_historical_forecasts --output /tmp/polaris-phase3-final` | Each of the seven generated files compared byte-identical to its retained counterpart with cmp. |
| `python -m scripts.report_forecast_verification` | Generated both research reports. |
| `pytest -q tests/test_historical_forecast_verification.py` | 5 passed in 3.03 s, including two deterministic offline executions. |
| `pytest -q` | 151 passed in 37.17 s. Five existing dependency deprecation warnings. |
| `ruff check .` | Passed. |
| `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/prepare_verification_sic.py scripts/verify_historical_forecasts.py scripts/report_forecast_verification.py` | Passed on 31 files after correcting type narrowing in the interval scorer. |

### Scientific implications

Twenty distinct strict SIC issue dates comprise 13 previously examined issues and seven forward holdout issues. Independent event count is unknown. The 72 h primary score improved slightly while coverage declined and width increased. No general calibration gain is established. The retrospective CNN had higher MAE than persistence at all three horizons.

### Remaining issues

There are zero strict or exact retrospective joint cases. The archived date-only drift test has two icebergs. Historical CRPS requires a full predictive distribution. A single forward temporal block precludes a defensible event-level confidence interval. The December 3 reservation was preserved.

### Next priority

Preregister a multi-season SIC replication on disjoint event windows. Historical B1 versus B2 route testing requires time-qualified Weddell observations, archived forecast forcing and independently verifiable route outcomes.

## Scientific validation Phase 2 · Environmental acquisition and matching · 29 November 2026

### Phase completed

Registered the development study at `d44eb6f`. Checkpoint `bfa8446` contains acquisition, offline matching, masked field adapters, endpoint ledgers, tests and an independent native-grid SIC sensitivity analysis. [Report and reproduction instructions](ENVIRONMENTAL_DATA_ACQUISITION.md)

### Root cause

All Phase 1 original-position pairs have calendar-day precision. Their origin and target clocks and contemporaneous origin release are unknown. Reanalysis and final SIC provide retrospective environmental context only.

### Code changes

Added `configs/environmental_matching.json`, `scripts/match_environment.py`, `scripts/check_endpoint_sampling.py`, `tests/test_environmental_matching.py`, source and evaluation directories named `environmental_matching`, the environmental report and the protocol amendment. No forecasting or routing algorithms changed.

### Verification

Executed from the repository root with `/workspace/work/venv/bin` executables. `python -m scripts.match_environment --acquire` retained 199,656 bytes of original GFS messages and index and reused verified SIC and prescribed forcing. `python -m scripts.match_environment --output /tmp/env-verify --acquire` and an offline default run produced byte-identical counts, cases, coverage and manifest (four successful `cmp` checks). Two runs of `python -m scripts.check_endpoint_sampling` matched by SHA-256. `pytest -q` passed 146 tests in 34.78 s with five existing deprecation warnings. `ruff check .` passed. `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/match_environment.py scripts/check_endpoint_sampling.py` passed on 30 files, and the two new scripts passed with `--check-untyped-defs`.

### Scientific implications

The 96 selected pairs from seven IDs had valid paired-date endpoint coverage for SIC, ERA5 10 m winds and GLORYS near-surface currents. None qualified for exact-hour retrospective evaluation or strict replay. Native and regional SIC sampling differed by up to 18 percentage points at the same reported coordinates. The archived GFS pilot established authentic model values and clocks for one development calendar pair and six corridor endpoints.

### Remaining issues

Coverage outside the selected development dates is unassessed. Original track times, release evidence and time-resolved route-wide forcing are missing. No historical B1/B2 result can be calculated. The independent December 3 period is unscored.

### Next priority

Verify provider-native iceberg acquisition times and release provenance for a development trajectory, then evaluate an exact-lead drift baseline before considering route decisions.

## Historical iceberg eligibility census · 29 November 2026

### Phase completed

From base `69fce63`, checkpoint `fecc169` records the 647-member BYU v8 census, dated USNIC acquisitions, USAP catalog check, source metadata, protocol amendment, offline ledgers and regression tests. [Scientific results and licenses](iceberg_telemetry.md#frozen-region-observation-census-29-november-2026)

### Root cause

Calendar-day positions are plentiful. Exact observation UTC and contemporaneous per-fix availability are missing. Multiple sensors and overlapping date windows can inflate apparent replication.

### Code changes

Added `scripts/census_iceberg_pairs.py`, `tests/test_census_iceberg_pairs.py`, the `berg_census` source and evaluation directories, and updated the telemetry report and validation protocol.

### Verification

Executed with `/workspace/work/venv/bin` executables. Acquisition and replay used `python -m scripts.census_iceberg_pairs --acquire` and `python -m scripts.census_iceberg_pairs`. Repeated offline output passed `sha256sum -c /tmp/berg-result-digests` for all three artifacts. `pytest -q` gave 134 passed in 32.64 s with five existing deprecation warnings. `ruff check .` passed. `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/census_iceberg_pairs.py` passed on 29 files. The additional `mypy --explicit-package-bases --ignore-missing-imports --check-untyped-defs scripts/census_iceberg_pairs.py` passed after annotating the interval accumulator. Focused tests passed again (2/2).

### Scientific implications

116,720 distinct original-position date pairs across 162 IDs; 21,177 intervals can be selected without sharing dates within an ID. Zero exact-hour retrospective cases and zero strict historical replay cases at each lead. No coupled route outcome was evaluated.

### Remaining issues

The catalog end date disagrees with the source bytes. The ledger retains both provenance and the affected subset counts. The regional records still need native observation timestamps, documented measurement lineage and original release clocks. The Ross GPS material belongs to a separate study.

### Next priority

Obtain original region-overlapping source-scene or analyst records keyed to BYU/USNIC iceberg IDs, carrying acquisition and first-public-release clocks. Retain the December reservation. The observation gate for joint environmental matching is still open.

## Scientific validation · Tagged iceberg telemetry and endpoint SIC · 27 November 2026

### Phase completed

Audited Ross Sea GPS export lineage and checked all published Weddell deployment endpoints for short-lead verification. Performed the independent retrospective SIC endpoint diagnostic under rule checkpoint `01257a3`. Code, original inputs, results and tests are at `085a5b6`. [Scientific report](iceberg_telemetry.md)

### Root cause

All seven USAP station text previews describe an interpolated common timeline. The public catalog lists no native MATLAB asset. The Weddell table has deployment and final-transmission dates without per-fix UTC clocks or contemporaneous release evidence. Twelve transmitter IDs were reused, requiring deployment-specific matching.

### Code changes

Added the sampling rule, offline verifier, regression tests, 12 source records, source manifest and endpoint ledger. The verifier uses the existing SIC quality and water masks and keeps provider-flagged coordinates unavailable. [Verifier](../scripts/verify_iceberg_telemetry.py) · [Measured output](../data/evaluation/scientific_validation/iceberg_telemetry.json)

### Verification

From the repository root with executables in `/workspace/work/venv/bin`:

| Command | Result |
|---|---|
| `python -m scripts.verify_iceberg_telemetry --acquire` | 51 deployments, 49 unflagged endpoint pairs, one pair three calendar days apart. |
| `python -m scripts.verify_iceberg_telemetry` followed by `python -m scripts.verify_iceberg_telemetry --output /tmp/telemetry-replay.json` and `cmp data/evaluation/scientific_validation/iceberg_telemetry.json /tmp/telemetry-replay.json` | Byte-identical offline output. |
| `pytest -q` | 132 passed in 34.93 s. One Starlette warning and four pyproj/NumPy single-cell array conversion deprecation warnings. |
| `ruff check .` and `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/verify_iceberg_telemetry.py` | Passed; mypy checked 29 source files. |

### Scientific implications

Transmitter 14955 moved 17.03 km between its 19 and 22 December 2002 endpoints. Daily retrospective SIC was 0.23 and 0.00 at the two sampled water cells. The second value carried weather-filter bits. Both endpoints are outside the original navigation box. The observations support a dated displacement comparison only.

### Remaining issues

Zero new eligible joint episodes. Native positions, event clocks, observation-level release records and matched historical forcing remain outstanding. The 3 December reserved comparison is unscored.

### Next priority

Obtain the original GPS time, position and error arrays with deployment and release metadata. A release-independent archival drift benchmark can proceed when original timed fixes are verified.

## Scientific validation · Regional operational current pilot and track clocks · 27 November 2026

### Phase completed

Verified three issue-valid regional RTOFS surface-current fields for a new development issue and checked further sources of timestamped iceberg evidence. Design checkpoint `dd8994d` precedes data checkpoint `f801f4c`. The independent reservation is 3 December at 18:00 UTC. [Feasibility report](c1_operational_followup.md)

### Root cause

Global surface prognostic NetCDFs are available within NOMADS retention. The cloud-optimized inventories for the older cycles do not include these global fields. The new primary chart has no per-feature observation timestamp. Nearby Sentinel-1 acquisitions have genuine scene and publication clocks but zero exact verification-time overlaps at the four old issue/site queries. Three of four sampled warnings repeat one D33A location.

### Code changes

Added the follow-up design, bounded native-field extraction and scene/track source checks, offline regression tests, the source pack, and the numerical report. Older evaluations remain intact. [Config](../configs/c1_source_followup.json) · [Verifier](../scripts/c1_operational_followup.py) · [Source manifest](../data/acquisition/c1_followup/manifest.json) · [Result](../data/evaluation/scientific_validation/c1_followup.json)

### Verification

The Python commands used `/workspace/work/venv/bin` executables from the repository root.

| Executed command | Outcome |
|---|---|
| `python -m scripts.c1_operational_followup --acquire` | 68 evidence records. Four scene queries and three issue-valid local vector fields. |
| `python -m scripts.c1_operational_followup --output /tmp/c1-followup-repeat.json` and `cmp data/evaluation/scientific_validation/c1_followup.json /tmp/c1-followup-repeat.json` | Offline replay matched byte for byte. |
| `pytest -q` | 130 passed in 29.60 s. One existing upstream Starlette deprecation warning. |
| `ruff check .` | Passed. |
| `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/c1_operational_followup.py scripts/acquire_c1.py scripts/c1_native_current.py scripts/verify_c1_acquisition.py` | Passed on 32 source files. |

### Scientific implications

The 26 November pilot produced paired eastward/northward currents at 44 of 44 local native cells at each of 24, 48 and 72 hours. Each retained file vintage met the issue cutoff and each embedded valid time matched its target. The first model layer has no verified fixed depth in metres. These findings establish input availability only. The original two-issue historical ledger still has zero eligible joint episodes.

### Remaining issues

A timed, release-traceable same-ID series, route-wide forcing and independent verification are outstanding. The December period is future and unscored. After checkpointing the source pack the workspace filesystem reported 7.9 MB available; a new acquisition of similar size will require additional storage.

### Next priority

Acquire individually timestamped positions and preserve the operational current files within their retention period for a new evaluation. Retain abstentions and verify the route-wide space/time coverage before comparing coupled and independent decisions.

## Scientific validation · Historical C1 acquisition and SIC fallback · 27 November 2026

### Phase completed

Verified a two-issue Weddell acquisition and eligibility census and executed the independently specified SIC fallback. Study selection was frozen at `5838045`. Code, acquired evidence and results are checkpointed at `e829c6e`. [Scientific feasibility report](c1_historical_acquisition.md)

### Root cause

All 12 candidate horizon rows (four issue–iceberg combinations) failed. USNIC supplied six regional, day-precision fixes for two bergs, spaced weekly. The most recent listed position was already at least 138 hours old at issue. BYU v8 supplied zero original NIC or ASCAT rows in this window. Neither the required timed same-ID targets nor a release-verified origin was established. A separate current-data blocker persists. Six Copernicus vintages were later hindcasts, and the six identified as-issued RTOFS binary objects have yet to yield verified regional numeric vectors.

### Code changes

Added the frozen study config, acquisition and offline validation commands, ETag-checked HDF5 range sampling, case and forecast-clock checks, and regression tests. Committed 78 original source assets or HTTP evidence records, their checksums and acquisition metadata, and three generated evaluation outputs. Forecasting, hazard and routing code have no changes in these checkpoints. [Source manifest](../data/acquisition/c1_v1/manifest.json) · [Case ledger](../data/evaluation/scientific_validation/c1_acquisition/ledger.json)

### Verification

Commands ran from the repository root with executables in `/workspace/work/venv/bin`. Python 3.12.14, GDAL 3.10.3, h5py 3.16.0 and HDF5 2.0.0 were used.

| Command executed | Outcome |
|---|---|
| `python -m scripts.acquire_c1` | Retrieved the evidence incrementally. Final cache verification returned 78 records. |
| `python -m scripts.verify_c1_acquisition` | 78 verified records, 12 candidate rows, zero eligible joint origins. |
| `python -m scripts.verify_c1_acquisition --output /tmp/c1-reproduced` followed by `diff -qr data/evaluation/scientific_validation/c1_acquisition /tmp/c1-reproduced` | All three outputs byte-identical. |
| `pytest -q` | 128 passed in 31.16 s. One upstream Starlette TestClient deprecation warning. |
| `ruff check .` | Passed. |
| `mypy --explicit-package-bases --ignore-missing-imports polaris scripts/acquire_c1.py scripts/verify_c1_acquisition.py scripts/c1_native_current.py` | Passed, 31 source files. An initial invocation without explicit package bases stopped at duplicate module discovery in the scripts namespace. |

### Scientific implications

Decoded issued GFS wind pairs at all 1,408 grid centres for all six issue/lead combinations. For one development horizon, two near-surface Copernicus vectors were decoded at the prior bulletin locations and excluded by vintage. The frozen SIC persistence experiment scored 1,129 QA-valid water cells on each of three reserved target days. Reserved MAE was 0.04636, 0.03989 and 0.04179 at nominal 24, 48 and 72 hours. Both issues used a daily SIC input aged 114 hours and one second after coverage end. [Full SIC scores](../data/evaluation/scientific_validation/c1_acquisition/sic_persistence.json)

### Remaining issues

The census produced **zero eligible historical joint episodes** within its bounded region and dates. C1 has no held-out route-decision comparison here. One reserved SIC issue, repeated iceberg IDs and spatially correlated pixels limit inference. Original publication hours for USNIC reports, a regional issue-valid current decode and intermediate trajectory support remain unresolved.

### Next priority

Acquire a provider archive with timestamped and release-traceable short-lead tracks, obtain a regional RTOFS extraction with masks and orientation, and freeze a new evaluation period before comparing route decisions.

## Scientific validation · Issued forcing source check · 27 November 2026

After forecast checkpoint `13b5114`, the first frozen midnight issue and its 24 h lead were probed online. Six corridor endpoints had both decoded GFS 10 m wind components at the correct cycle and valid time. The corresponding RTOFS diagnostic object supplies depth-averaged currents. It cannot supply the required near-surface velocity for this issue. This finding narrows the original metadata-only inventory. The [source-check report](historical_forecast_contrasts.md#follow-up-on-the-public-forecast-objects) records the sampling scope and the available regional alternatives.

Added `scripts/probe_issued_forcing.py`, `tests/test_issued_forcing_probe.py` and [retrieval evidence](../data/evaluation/scientific_validation/issued_forcing_probe.json). Ran `python -m scripts.probe_issued_forcing --output data/evaluation/scientific_validation/issued_forcing_probe.json` and repeated it with `--output /tmp/polaris-nov27-probe.json`. The outputs matched under `cmp`. Final `pytest -q` passed **115 tests**, with one existing Starlette warning. `ruff check .` passed and `mypy polaris scripts/evaluate_historical_policy.py scripts/evaluate_historical_contrasts.py scripts/probe_issued_forcing.py --ignore-missing-imports` passed on 30 files.

The historical joint experiment is blocked by the absence of release-stamped short-lead iceberg origin/target episodes and matched near-surface current coverage. The single wind check supplies neither requirement. Next acquire co-located, timestamped track observations and as-issued near-surface currents, then rerun eligibility on an independently reserved period before making a confirmatory comparison.

## Scientific validation · Independent historical forecast contrasts · 27 November 2026

After the historical C2 checkpoint `1a3c630`, both remaining forecast contrasts in the protocol were executed on the frozen historical cases. Added `polaris/historical_contrasts.py`, `scripts/evaluate_historical_contrasts.py`, `tests/test_historical_contrasts.py`, the [paired case results](../data/evaluation/scientific_validation/forecast_contrasts.json) and the [scientific report with the source checks](historical_forecast_contrasts.md). This work used the archived fits and existing metrics.

At 72 hours and 80% nominal, the regime-specific minus as-of pooled interval-score difference averaged −0.13157 across 13 issues. Empirical coverage decreased from 54.84% to 52.80%. The unstratified issue-block fit tied the pool. At 48 hours, prescribed wind-plus-current drift increased mean FDE by 15.70 km against constant velocity on seven endpoints from two bergs.

| Executed check | Result |
|---|---|
| `python -m scripts.evaluate_historical_contrasts` followed by a repeat with `--output /tmp/polaris-nov27-forecast.json`; `cmp data/evaluation/scientific_validation/forecast_contrasts.json /tmp/polaris-nov27-forecast.json` | Byte-identical output. |
| `pytest -q tests/test_historical_contrasts.py tests/test_forecast_calibration.py` | 7 passed. |
| `pytest -q` | 114 passed. One existing upstream Starlette TestClient deprecation warning. |
| `ruff check .` and `mypy polaris scripts/evaluate_historical_policy.py scripts/evaluate_historical_contrasts.py --ignore-missing-imports` | Passed. mypy checked 29 files. |
| Local BYU original-flag extraction and the USNIC dated-pair census, reproduced by the code in the report | BYU contained zero regional ASCAT/NIC fixes in the 2026 window. USNIC supplied six week-separated pairs and zero at the three required leads. |

**External data blocker.** Historical joint C1 still has zero eligible episodes. The additional checked sources cannot supply release-stamped short-lead track pairs. The prescribed experiment uses later reanalysis, and the issued forcing audit contains metadata only. The next task is acquisition and eligibility verification of a time-stamped same-berg observation series and corresponding as-issued gridded forcing. A confirmatory test also requires independent episodes in a newly reserved period. The eligible frozen-data analyses are complete.

## Scientific validation 2 · Historical SIC-only evidence policies

Completed the next feasible experiment in the protocol after eligibility checkpoint `054bec4`. Added `polaris/historical_policy.py`, `scripts/evaluate_historical_policy.py`, `tests/test_historical_policy.py`, the [case-level output](../data/evaluation/scientific_validation/c2_sic.json), and [scientific report](historical_sic_policy.md). Production forecasting, routing, evidence thresholds and historical metrics retain their existing implementations.

B2 selected 52/156 routes, including 38 evidence-ineligible selections. B3 selected 14/156, all eligible, with 38 additional abstentions. All 14 jointly observed schedules agreed across the two policies. Exposure and planned ETA differences were zero on seven dates. This verifies the evidence gate and documents its abstention cost. It provides no measured improvement in observed navigation harm.

`python -m scripts.evaluate_historical_policy` and a repeat with `--output /tmp/polaris-nov27-c2.json` produced byte-identical JSON (`cmp`). `pytest -q tests/test_historical_policy.py tests/test_historical_eligibility.py tests/test_historical_route_diagnostics.py` passed 16 tests. `ruff check .` and `mypy polaris scripts/evaluate_historical_policy.py --ignore-missing-imports` passed. The independent protocol tasks available next are descriptive forecast contrasts on the frozen SIC and prescribed drift cases.

## Scientific validation 1 · Historical eligibility

The issue census and experimental design passed verification. The 71-row UTC ledger contains 26 held-out issue clocks on 13 dates. All 22 regional 2026 iceberg fixes overlap valid SIC. Zero same-berg origin–target pairs at 24/48/72 hours and unavailable issue-time joint forcing block C1. The separate prescribed drift archive supplies 11/7/5 test endpoints on two bergs. The SIC-only replay supplies seven paired issue dates under the release-aligned clock.

The added files are `polaris/historical_eligibility.py`, `scripts/audit_historical_eligibility.py`, `tests/test_historical_eligibility.py`, the two census artifacts under `data/evaluation/scientific_validation/` and the [scientific validation protocol](SCIENTIFIC_VALIDATION_PROTOCOL.md). The protocol records source limitations, chronological freezes, geographic controls, hypotheses, and the original 110-test verification. On 27 November the audit was run with `python -m scripts.audit_historical_eligibility --output /tmp/polaris-nov27-census`; `diff -rq data/evaluation/scientific_validation /tmp/polaris-nov27-census` was empty and `pytest -q tests/test_historical_eligibility.py` passed all five tests. The preceding checkpoint `09d0ae8` records the exact Git-managed source contents of the verified route-optimization release.

## Route optimization improvement · 24 November 2026

### Phase completed

Improved risk-sensitive routing in the Phase 7 working tree based on `4533dc89726f6a64d268a2247e9b00d29016540e`. Reproduced all six archived synthetic fixture records, including all timed paths and scores, before changing the optimizer. The old and new routing module hashes are recorded in the two new result files.

### Root cause

Five exact winners were absent from the scalar A* candidate pool. The full-path CVaR computation agreed with independent rescoring. The scalar searches could discard a route with a different distribution of accumulated member losses even though that route scored better after later legs.

### Code changes

| File | Modification |
|---|---|
| `polaris/routing.py` | Added a single sweep of feasible waypoint substitutions for the original safer and balanced incumbents. Full replay recalculates timings, eligibility and route-level member losses. The original candidates are retained. |
| `polaris/routing_validation.py` | Extracted fixture construction for reuse in timing measurements and allowed larger ensembles for fractional-tail tests. Enumeration and independent objective calculations are preserved. |
| `configs/route_optimization.json`, `scripts/benchmark_route_optimization.py` | Added three synthetic exact fixtures and a common runner for enumeration and five cold-graph optimizer timings per case, including one regional demo. |
| `tests/test_evidence_routing.py` | Pinned bounds on archived gaps, checked all objectives against their prior scores, added fractional-tail and multi-bin exact comparisons, and tested a detour whose later arrival encounters missing data. |
| `data/evaluation/route_optimization/before.json`, `after.json` | Saved both executed benchmark runs separately, including all scores, paths, candidate counts, feasibility, CVaRs and timing samples. |
| `docs/routing_correctness.md`, `docs/CODEX_IMPLEMENTATION_STATUS.md` | Recorded measurements, the remaining local optimum, verification, and reproduction instructions. |

### Verification

Commands ran in `/workspace/polaris`. Python, pytest, Ruff and mypy below resolve to `/workspace/work/venv/bin/`.

| Command or check | Result |
|---|---|
| `python -m scripts.benchmark_route_optimization --output data/evaluation/route_optimization/before.json` | All six original scientific records matched the archived Phase 5 cases. Reproduced 15/20 exact feasible objectives, 45.91% worst gap. |
| `pytest -q tests/test_evidence_routing.py -k 'archived_exact or fractional_tail_and_multibin'` before the algorithm change | Confirmed failure of the improvement assertion (five original gaps). Also found an initial test fixture with 37 km spacing allowed one-bin winning routes. Increased spacing to 51 km to exercise multi-bin travel for the 25 km/h vessel. The three added cases then passed on the old solver; the saved before/after runs use the same 51 km input. |
| `python -m scripts.benchmark_route_optimization --output data/evaluation/route_optimization/after.json` | 18/20 archived and 12/12 added exact feasible objectives. Worst gap 17.44%. All 36 feasibility decisions matched enumeration. |
| `python -m scripts.benchmark_route_optimization --output /tmp/polaris-waypoint-repeat.json` | Compared all nine case records excluding timing. Paths, scores, CVaR and feasibility reproduced exactly. |
| `pytest -q tests/test_evidence_routing.py` | 19 passed, including full-route replay after a timing change. |
| `pytest -q` | 105 passed. One upstream Starlette TestClient deprecation warning. |
| `ruff check .`, `mypy polaris scripts/benchmark_route_optimization.py --ignore-missing-imports`, `git diff --check` | Passed. mypy checked 25 source files. |
| `POLARIS_PORT=8784 POLARIS_PYTHON=/workspace/work/venv/bin/python /workspace/work/venv/bin/python -m scripts.verify_offline_demo` | Started the actual FastAPI application with outbound TCP and UDP blocked. |
| `POLARIS_URL=http://127.0.0.1:8784 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` | 9 passed against the running application, including route generation, live route table, and replanning. |

### Scientific implications

On the original 20 feasible objective comparisons, mean relative gap fell from 3.87% to 1.00%. In the largest-gap case the safer route's forecast CVaR₉₀ fell from 3.397 to 2.271 severity-hours. The exact safer route scored 1.706 severity-hours on this metric. Median regional demo optimization time increased from 0.764 to 0.863 seconds. The added fixtures all matched before and after. [Full results and per-objective comparison](routing_correctness.md)

### Remaining issues

Two objectives on the persistent-anomaly ice-capable fixture still miss the exact path. Its two intermediate waypoint changes must be considered together to reach it from the new selection. Enumeration uses the same finite forecast bins and edge constraints. General optimality and operational safety remain unverified.

### Next priority

This routing phase is complete. A future routing study could measure the additional cost and benefit of searching paired-waypoint changes on independent fixtures.

## Phase 7 engineering and scientific readiness for PolaRIS v2

### Phase completed

**Complete · 22 November 2026.** The native SIH demonstration passed with the application running locally and outbound networking blocked at the server and browser boundaries. Verification used the working tree based on `4533dc89726f6a64d268a2247e9b00d29016540e`, including the earlier phase changes.

### Root cause

The observed SIC overlay drew the observation field, but the map inspector always displayed forecast SIC. The live browser comparison reproduced 52.8% displayed against a 53.4% observation. The inspector now selects the matching field and identifies its source.

### Code changes

- Updated the SIC inspector and identified the research view as the frozen v2 report set.
- Expanded the Playwright suite with live HTTP contract checks, browser/API numeric comparisons, provenance checks, and offline request enforcement. Added a Linux verification launcher and GitHub Actions workflow.
- Updated the installation and demo guide. The [readiness report](phase7_readiness.md) classifies each component and records test commands, changed files, and blockers.

### Verification

| Command or procedure | Result |
| --- | --- |
| `python -m pip install -e '.[dev]'` with cached dependencies, `python -m pip check`, and clean cached `npm ci --offline` | Passed. |
| `pytest -q`, `ruff check .`, `mypy polaris scripts/verify_offline_demo.py --ignore-missing-imports` | 101 passed and both static checks passed. |
| `npm --prefix frontend run build` | Passed with local Swagger assets. |
| `POLARIS_PORT=8773 POLARIS_PYTHON=/workspace/work/venv/bin/python /workspace/work/venv/bin/python -m scripts.verify_offline_demo`, followed by `POLARIS_URL=http://127.0.0.1:8773 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` | 9 passed. Browser tests verified no attempted off-origin requests. |
| `docker build --check -f docker/Dockerfile .` and `docker compose config --quiet` | Passed. Actual build and cached-image launch hit the rootless Docker storage limit. |
| `python -m scripts.evaluate_revision --output /tmp/polaris-phase7-v2` and the five Phase 2–6 evaluators | All completed, including optional CPU CNN inference. Nine Phase 2–6 scientific artifacts reproduced byte-for-byte. |

### Scientific implications

The dashboard identifies simulated navigation forecasts and distinguishes synthetic, archival, prescribed-forcing, and issue-time evaluation reports. Archived science was reproducible. Phase 2–6 evidence and limitations remain applicable, including the 45.91% maximum small-grid routing approximation gap and the original corridor's null VOI result.

### Remaining issues

Docker image execution needs a host with more writable layer storage. The hosted CI run and presentation-machine rehearsal are pending. Joint historical validation still needs matched issue-time iceberg observations and independent navigation outcomes.

### Next priority

Phase 7 concludes this session.

## Phase 6 C3 decision-aware value of information for PolaRIS v2

### Phase completed

**Complete · 22 November 2026.** Worked from `main` at `4533dc89726f6a64d268a2247e9b00d29016540e` with the earlier phase changes in the working tree. Reproduced the zero-regret corridor result and ran three separate synthetic route controls with four acquisition policies and five cost levels.

### Root cause

The prior minimum-exposure route was the realized minimum in all 24 reserved Weddell environments. This held for the original three objective winners and the four generated candidates. None of the three catalog readings changed the forecast-optimal action after conditioning. Random and maximum-uncertainty acquisition incurred cost without changing routes. Decision-aware acquisition chose no reading.

### Code changes

- `polaris/voi.py` validates candidate measurements and fit/holdout alignment, computes conditional forecast decisions from member subsets, and records route changes, acquisition cost, and gross and net realized regret. The chooser can abstain when every eligible reading has nonpositive net value.
- `polaris/api.py` values observations across the full generated assessed candidate set. The endpoint remains a synthetic report.
- `polaris/voi_ablation.py`, `configs/voi_ablation.json` and `scripts/evaluate_voi_ablation.py` add a reproducible audit and controlled experiments. Scientific metrics and measured runtime are stored separately under `data/evaluation/phase6`.

### Verification

| Command | Result |
| --- | --- |
| `/workspace/work/venv/bin/pytest -q tests/test_voi_ablation.py` | 9 passed. |
| `/workspace/work/venv/bin/pytest -q` | 101 passed. One existing upstream TestClient deprecation warning. |
| `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris scripts/evaluate_voi_ablation.py --ignore-missing-imports` | Passed. |
| `/workspace/work/venv/bin/python -m scripts.evaluate_voi_ablation` | Wrote Phase 6 results and timings. |
| `/workspace/work/venv/bin/python -m scripts.evaluate_voi_ablation --output /tmp/polaris-phase6-repeat` and `cmp` on the scientific results | Scientific report reproduced byte-for-byte. |
| Recomputed `decision_control` and `synthetic_report` with frozen v2 settings | Original mechanism and corridor results matched after excluding runtime metadata. |
| `git diff --check` and `git diff --exit-code -- data/archive data/evaluation/v2 data/synthetic_metrics.json` | Passed. |

### Scientific implications

At reference acquisition costs, decision-aware selection reduced mean regret including cost by 1.522 severity-hours per held-out episode in the persistent-regime control and 0.262 in the weak-indicator control. It changed the prior route in 205 and 220 of 384 episodes respectively. It requested no reading in the dominant-corridor control or in the weak-indicator case at 5× and 10× cost. See the [C3 evaluation report](decision_aware_information.md) for all policies, costs, and measured runtimes.

### Remaining issues

C3 remains exploratory. The route controls use a fixed route menu, a binary conditioning rule and simulated costs. The Weddell fixture gives no measured navigation benefit. Existing Antarctic archives do not establish C3 benefit with matched issue-time acquisitions and realized route outcomes.

### Next priority

Phase 6 concludes this session.

## Phase 5 C2 evidence-aware decisions and routing correctness for PolaRIS v2

### Phase completed

**Complete · 22 November 2026.** Worked from `main` at `4533dc89726f6a64d268a2247e9b00d29016540e` with the prior phase changes present in the working tree. Verified observation handling, pre-departure replanning, timed member loss, and discrete route optimization.

### Root cause

Observation quality relied on the explicit SIC missing flag, so an invalid observed value could appear assessed with a finite forecast. Zero-length replay collected warnings only from edges. Both issues had failing regressions before correction. The exact benchmark exposed a separate limitation in approximate routing. Some full-route CVaR optima were absent from the generated candidate paths.

### Code changes

- `polaris/quality.py`, `hazard.py`, `api.py` share the physical observation validity rule across evidence, route eligibility and public estimates. `polaris/routing.py` carries evidence warnings from the route origin.
- `polaris/evidence_ablation.py` and `routing_validation.py` implement the matched C2 evaluation, bounded exact routing, analytic member-loss control and hysteresis control.
- `configs/evidence_routing.json` and `scripts/evaluate_evidence_routing.py` reproduce both reports under `data/evaluation/phase5`. Regressions cover the API, freshness gates, missing arrivals, vessel SIC and iceberg constraints, horizon-aware replay, tail integration and hysteresis.

### Verification

| Command | Result |
| --- | --- |
| `/workspace/work/venv/bin/pytest -q tests/test_evidence_routing.py` before the fixes | Five regressions reproduced the two defects. |
| `/workspace/work/venv/bin/pytest -q tests/test_evidence_routing.py tests/test_engine_regressions.py tests/test_science.py tests/test_api.py` | 66 passed. |
| `/workspace/work/venv/bin/pytest -q` | 92 passed. One existing upstream TestClient deprecation warning. |
| `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris scripts/evaluate_evidence_routing.py --ignore-missing-imports` | Passed. |
| `/workspace/work/venv/bin/python -m scripts.evaluate_evidence_routing` | Wrote both Phase 5 JSON reports. |
| `/workspace/work/venv/bin/python -m scripts.evaluate_evidence_routing --output /tmp/polaris-phase5-final-repeat` followed by `cmp` on both JSON reports | Byte-identical reproduction. Recorded module fingerprints matched the current source. |
| Recomputed `polaris.evaluate.synthetic_report` and `polaris.route_benchmarks.route_benchmarks` with the frozen v2 configuration | Scientific results matched the original JSON reports after dropping runtime metadata. |
| `git diff --check` and `git diff --exit-code -- data/archive data/evaluation/v2 data/synthetic_metrics.json` | Passed. |

### Scientific implications

- Across 12 synthetic cases and two vessels, B2 selected 12 evidence-ineligible schedules and B3 selected zero. Abstentions rose from 2 to 12 out of 24. In the 12 paired selections, the two B3 detours increased mean exposure and CVaR on the shared simulated realizations. Review-age evidence triggered replanning without changing expected or tail exposure.
- The timed control matched every analytic member loss and fractional CVaR calculation. The forecast update preserved the absolute departure. The bounded references agreed on feasibility in all 24 entries and exposed five positive gaps in 20 feasible comparisons. The largest normalized score gap was 0.056936, or 45.91% relative to the exact score.
- [Evidence-quality ablation](evidence_quality_ablation.md) and [routing correctness](routing_correctness.md) contain the full findings and commands.

### Remaining issues

The candidate-based optimizer has no general optimality guarantee. The exact reference shares the grid, edge model and movement assumptions. The C2 evidence effects were measured on synthetic stress cases. Joint historical validation remains limited by the lack of verified matched iceberg observations.

### Next priority

Phase 5 concludes this session.

## Phase 4 C1 coupled forecast uncertainty for PolaRIS v2

**Complete · 22 November 2026.** Worked from `main` at `4533dc89726f6a64d268a2247e9b00d29016540e` with the Phase 2 and 3 work already present. The new evaluation compares matched forecast marginals on shared synthetic truth blocks.

- **Original tie.** B1 and B2 selected the same timed path. It had zero forecast iceberg proximity exposure in all 24 members, so shuffling tracks left member losses, expected exposure, and CVaR unchanged. The original frozen scientific results reproduced.
- **Dependence and propagation.** The 72-hour SIC/iceberg-displacement correlation was −0.531 for B2 and +0.049 for the original B1. Re-pairing preserved complete track marginals and serial structure. SIC/forcing–iceberg covariance reached the path loss vector. Across the expanded matrix, 21 of 35 matched candidate-path cases changed forecast CVaR under at least one permutation. Fixed-path expected additive exposure matched across pairings.
- **Decision ablation.** Evaluated four labeled synthetic designs, two vessels, three tail weights and three independent permutations. Native and common candidate comparisons selected the same timed route in 71 of 72 B1/B2 contrasts. At triple tail weight, one corrected-east–west research-vessel comparison changed route. B2 reduced mean simulated exposure by 0.358 severity-hours and realized CVaR by 0.491, with 14.64 km more distance and two more travel hours. The mean exposure difference across the full matrix was −0.005 severity-hours.
- **Limits.** The single changing choice drives the aggregate effect. The experimental forcing shares one synthetic driver, and the held-out sample comes from that simulator. Real-data C1 validation remains limited by the missing matched issue-time iceberg observations.

### Verification

| Command | Result |
| --- | --- |
| `/workspace/work/venv/bin/python -m scripts.evaluate_coupling_ablation` | Wrote the fixed-design results and path diagnostics under `data/evaluation/phase4`. |
| Repeat with `--output /tmp/polaris-phase4-repeat` and compare with `cmp` | Byte-identical reproduction. |
| Re-run `polaris.evaluate.synthetic_report` in a temporary directory | All frozen primary scientific fields matched after excluding runtime metadata. |
| `/workspace/work/venv/bin/pytest -q tests/test_coupling_ablation.py tests/test_science.py tests/test_engine_regressions.py` | 39 passed. |
| `/workspace/work/venv/bin/pytest -q` | 76 passed. One existing upstream TestClient deprecation warning. |
| `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris scripts/evaluate_coupling_ablation.py --ignore-missing-imports` | Passed. |

See the [C1 research report](coupled_uncertainty.md) for the forcing checks, matched protocol and decision outcomes.

## Phase 3 scientific forecast calibration for PolaRIS v2

**Complete · 22 November 2026.** Worked from `main` at `4533dc89726f6a64d268a2247e9b00d29016540e` with the Phase 2 changes already in the working tree. This is an offline interval study on the original 13 held-out SIC issues and frozen persistence predictions.

- **Diagnosis and cutoff.** The 24-hour 80% pooled radius was zero, while mixed ice had about 19 percentage points of validation error at the same percentile. Reproduced the frozen 80% coverages of 48.8%, 55.0% and 65.1%. The chronological split separated target dates, but one 72-hour and five 168-hour validation labels were published after the first held-out issue. The as-of fit retained 13, 12 and 8 labels at 24, 72 and 168 hours.
- **Methods.** Implemented as-of pooled, issue-block and forecast-SIC-regime issue-block comparisons. Scored all methods on identical valid pixels and dates. Recorded coverage, mean and median width, proper interval scores, tail misses, and per-issue, regime and input-age diagnostics.
- **Results.** At 95%, regime-block coverage rose from the as-of pool's 86.8%, 86.5% and 85.7% to 92.9%, 93.1% and 91.9%. Mean widths grew from 15.5, 20.0 and 29.0 to 27.4, 32.5 and 41.4 percentage points. At 80%, unstratified issue-block coverage was 56.0%, 54.8% and 65.7%. Regime blocks improved mixed-ice coverage and overall interval scores, while overall coverage fell at 72 and 168 hours against the as-of pool. Coverage remains descriptive for this dependent sample.
- **Iceberg audit.** The prescribed-forcing hindcast had 3, 2 and 3 calibration examples at 24, 48 and 72 hours. The audited issue-time archive contains zero exact matched iceberg targets there. The report preserves separate synthetic and prescribed-forcing reference metrics.

### Verification

| Command | Result |
| --- | --- |
| `/workspace/work/venv/bin/python -m scripts.evaluate_forecast_calibration` | Wrote `data/evaluation/phase3/forecast_calibration.json` and verified the frozen baseline. |
| Repeat with `--output /tmp/polaris-phase3-repeat` and compare the JSON files with `cmp` | Byte-identical reproduction. |
| `/workspace/work/venv/bin/pytest -q tests/test_forecast_calibration.py tests/test_archive_replay.py tests/test_science.py` | 30 passed. |
| `/workspace/work/venv/bin/pytest -q` | 72 passed. One existing upstream TestClient deprecation warning. |
| `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris scripts/evaluate_forecast_calibration.py --ignore-missing-imports` | Passed. |

The [Phase 3 report](forecast_calibration.md) includes the complete before/after comparison, reproduction command and sample limitations. The archived evaluation reports remain available as baselines.

## Phase 2 historical route feasibility for PolaRIS v2

**Complete · 22 November 2026.** The work used `main` at `4533dc89726f6a64d268a2247e9b00d29016540e` and preserved the Phase 1 status entry already in the Git diff. Both schedules were evaluated on the same 13 held-out dates with the existing 120-hour issue-time SIC age limit.

- **Archived midnight replay.** The 78 unsuccessful attempts reproduced. Every attempt was blocked by stale SIC at the endpoints. Eight issue days exceeded the threshold by one second. In 52 attempts at least one endpoint also reached the vessel SIC limit. The search was never reached. Geographic masks, missing SIC and graph disconnection accounted for zero failures.
- **Issue-time availability.** Recomputed cutoffs from coverage end, file creation and retained HTTP Last-Modified. Checked all 80 cached file digests and all 79 daily grids' embedded timestamps. The reader now reconciles cube and manifest availability and reconstructs the latest admissible vintage for training, validation and test index rows.
- **Real-data sensitivity experiment.** The median release clock time from 26 training vintages rounded up to 14:00 UTC. Applied that fixed hour to the original test dates. The training-selected corridor produced seven paired routes, each 350 km and 28 h. All 14 routes had observed SIC support and zero realized SIC exposure under this metric. The predefined corridors produced zero routes. The 64 remaining abstentions had 36 primary stale-input failures and 28 primary vessel-limit failures.
- **Diagnostics.** Each case reports input valid and available times, exact age and release lag, endpoint eligibility and SIC, overlapping blocking reasons, geographic and hazard connectivity layers, and whether the timed search ran. Search failures have separate spatial disconnection and time-horizon categories. The tracked v2 archive remains the frozen comparison.
- **Remaining data blocker.** The available records support a SIC-only retrospective control. The archive census found zero exact matched iceberg targets at 24, 48 and 72 hours. Joint historical route validation remains blocked.

### Verification

| Command | Result |
| --- | --- |
| `/workspace/work/venv/bin/python -m scripts.evaluate_nrt_routes` | Produced both checksummed summaries and detailed case files under `data/evaluation/phase2`. |
| `/workspace/work/venv/bin/python -m scripts.evaluate_nrt_routes --output /tmp/polaris-phase2.TLw0dO/repeat` and `diff -rq data/evaluation/phase2 /tmp/polaris-phase2.TLw0dO/repeat` | Byte-identical reproduction. A separate comparison preserved every original midnight case field. |
| `/workspace/work/venv/bin/pytest -q tests/test_historical_route_diagnostics.py tests/test_archive_replay.py` | 17 passed. |
| `/workspace/work/venv/bin/pytest -q` | 67 passed. One existing upstream TestClient deprecation warning. |
| `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris scripts/evaluate_nrt_routes.py scripts/evaluate_revision.py --ignore-missing-imports` | Passed. |

See the [Phase 2 evaluation report](historical_route_validation.md) for the failure counts, reproduction command and limits of observed daily SIC verification.

## Phase 1 baseline verification for PolaRIS v2

**PASS · 22 November 2026.** Tested `main` at `4533dc89726f6a64d268a2247e9b00d29016540e`. The working tree was clean at intake. The v2 ZIP passed its integrity check and matched all 102 tracked files at that revision. All 12 frozen v2 evaluation artifacts matched the hashes in their manifest. No `AGENTS.md` was found in the checkout or its workspace parents. The standalone independent verification audit was unavailable in the workspace, the ZIP, and the files linked from the open Page, so its findings could not be cross-checked.

### Repository review

| Area | Baseline reviewed |
| --- | --- |
| Data and forecasts | `data.py`, `forcing.py`, `public_forcing.py`, `issued_sic.py`, `historical_drift.py` and `seaice_ml.py` cover projected grids, masks, source cutoffs, SIC forecasts and tracked-iceberg motion. Cached products keep archival, prescribed and issue-time provenance separate. |
| Scientific decision pipeline | `scenarios.py`, `hazard.py`, `quality.py`, `routing.py`, `decision.py` and `voi.py` connect scenario members to vessel-specific exposure, timed route alternatives, whole-route CVaR, pre-departure updates and experimental observation selection. |
| Backend and frontend | `api.py` provides FastAPI contracts and serves the React/Vite dashboard and local API docs. Navigation uses the synthetic fixture. The Research view presents versioned experiment reports. |
| Tests and evaluation | Four Python test modules cover the science, archive, API and engine regressions. Five Playwright workflows exercise the built app. `scripts/evaluate_demo.py` reproduces the main synthetic report. The versioned runner also includes archived-data comparisons and supplemental synthetic controls. |

### Environment and executed checks

The environment initially failed to start and recovered before setup. Verification used Python 3.12.14, Node.js 24.22.3, npm 11.19.1 and system Chromium 156.0.8078.79. Dependency installation, builds and evaluation outputs stayed in an isolated copy. The setup command was run from `/workspace/polaris`.

```sh
run_dir=$(mktemp -d /tmp/polaris-phase1.XXXXXX)
mkdir "$run_dir/repo"
git archive HEAD | tar -x -C "$run_dir/repo"
```

The isolated directory was `/tmp/polaris-phase1.Zfif8D`. The following commands ran from its `repo` directory.

| Command | Result |
| --- | --- |
| `python -m venv .venv` | PASS. Created an isolated Python 3.12 environment. |
| `.venv/bin/python -m pip --disable-pip-version-check --cache-dir /tmp/polaris-phase1.Zfif8D/pip-cache install --retries 0 --timeout 15 -e '.[dev]'` | PASS. Installed the documented runtime and development dependencies. |
| `.venv/bin/python -m pip --cache-dir /tmp/polaris-phase1.Zfif8D/pip-cache check` | PASS. No broken requirements found. |
| `npm --prefix frontend ci --cache /tmp/polaris-phase1.Zfif8D/npm-cache` | PASS. Installed 73 packages from the lockfile. npm reported install-script approval notices for Scarf and esbuild. |
| `.venv/bin/pytest -q` | PASS. 58 passed in 33.83 s. Starlette emitted one upstream TestClient deprecation warning. |
| `.venv/bin/ruff check .` | PASS. All checks passed. |
| `.venv/bin/mypy polaris scripts/evaluate_revision.py --ignore-missing-imports` | PASS. No issues in 19 source files. |
| `npm --prefix frontend run build` | PASS. TypeScript, Vite production build and local Swagger asset copy completed. |
| `POLARIS_PYTHON=.venv/bin/python POLARIS_PORT=8871 POLARIS_SOURCE_BUNDLE=/workspace/work/PolaRIS-SIH26059-v2.zip ./scripts/demo.sh` | PASS. Served the isolated API and built dashboard on loopback. |
| `.venv/bin/python /tmp/polaris-phase1.Zfif8D/check_api.py` | PASS. 29 live HTTP checks, including the expected redirect and error responses. |
| `POLARIS_URL=http://127.0.0.1:8871 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` | PASS. All five Playwright workflows passed in 15.8 s. |
| `.venv/bin/python -m scripts.evaluate_demo` | PASS. Regenerated the B0–B3 synthetic report under `data/evaluation/demo` in the isolated copy. |
| `.venv/bin/python /tmp/polaris-phase1.Zfif8D/check_synthetic_supplements.py` | PASS. Recomputed coupling and evidence sensitivity, the exact route benchmark and the controlled VOI result. |

The HTTP checks exercised health, dashboard HTML, local Swagger and OpenAPI, download bytes, scenario member alignment, environment, both forecasts, iceberg retrieval, quality, hazard, route optimization and retrieval, replanning, observation value, and all eight research reports. The withheld cell returned unavailable hazard values, the route correction preserved the `2024-09-15T16:00:00Z` departure while changing the first forecast lead to two hours, and invalid requests returned the expected 404, 409 or 422 responses.

### Synthetic reproduction

The regenerated scientific fields matched the frozen v2 reports after omitting timing and the pipeline run envelope. The mean realized exposures in severity-hours were 5.519775 for B0 and 2.763539 each for B1, B2 and B3. The paired B2 minus B1 difference was 0.0, with a 95% bootstrap interval of [0.0, 0.0]. The evidence gate reduced unsupported selections from 3/7 to 0/7 while increasing abstentions from 1/7 to 3/7. The approximate optimizer matched the exact reference over 137 feasible timed paths. The separate VOI control reproduced a regret reduction of 1.575 severity-hours per observation. The main corridor VOI retained zero observed regret improvement.

### Findings and next action

- No required dependency was missing, and the requested baseline checks surfaced no runtime or test failures. CPU PyTorch is optional for the historical CNN. It was outside this fresh install and was unnecessary for the synthetic reproduction. The API served the cached CNN report.
- The Playwright fallback URL uses port 8000 while `scripts/demo.sh` defaults to 8765. The documented `POLARIS_URL` override worked against the isolated server.
- The existing historical SIC result records zero planned routes on all 13 held-out issues under the 120-hour freshness gate. The operational archive census records zero exact matched iceberg targets at 24, 48 and 72 hours. These gaps remain open for a later phase.
- This status report is the only repository file changed. Historical routing and the frozen results were left intact.
- Next action for review is to reconcile the standalone independent audit and confirm the intended SIC freshness acceptance criterion before changing historical routing.

## Phase 0

### Phase completed

Phase 0 established the baseline at revision `3800c0f` on a clean `main`. The two supplied PDFs and the existing source, configuration, and reports were reviewed. The separate independent audit Markdown and standalone regression file were unavailable in the workspace. The engineering prompt's findings are being reproduced independently. The existing repository is the source of record.

| Area | Inputs and outputs | Baseline implementation |
| --- | --- | --- |
| Ingestion | NOAA/NSIDC SIC, USNIC/BYU iceberg reports, scatterometer and public wind/current products → EPSG:3031 arrays, masks, source cutoffs and split manifests | `data.py`, `forcing.py`, `public_forcing.py`, archive scripts. Frozen regional files and checksummed source inventory under `data/archive`. |
| Forecasts and calibration | Observed SIC, prior track positions, and forcing where applicable → persistence, temporal CNN and physics/constant-velocity drift forecasts, interval and displacement metrics | `forecast.py`, `seaice_ml.py`, `issued_sic.py`, `historical_drift.py`. Frozen CNN checkpoint and benchmark only. |
| Scenarios, hazard and evidence | Time-split residual blocks and synthetic issue snapshots → coherent members, vessel severity, constraints and categorical evidence | `scenarios.py`, `hazard.py`, `quality.py`. Scenario generation works. Hazard missing-member and forcing defects confirmed. |
| Routing and decision | Time-expanded vessel graph and per-member exposure → multi-objective candidate routes, full-route CVaR, constrained replay and replanning trace | `routing.py`, `decision.py`, `voi.py`. Approximate candidate search with hysteresis. |
| Application | Scenario selections, forecast issue and route requests → typed JSON, local dashboard and bundled documentation | `api.py`, `frontend/src`. Existing FastAPI and React app works offline after setup. |
| Evaluation and tests | Frozen data or held-out simulator blocks → forecast reports, route ablations and regression checks | `evaluate.py`, `retrospective_routes.py`, `scripts/`, `tests/`, `frontend/tests/`. Historical route replay currently assesses SIC only. |

### Root cause

- `hazard.field` replaced missing SIC with zero and averaged invalid members into event frequency.
- The iceberg-assessment branch also controlled wind and current severity, including for callers that disabled only iceberg assessment.
- The departure integer is implicitly relative to the initial demo issue. The update shifts initial track position by 100 projected km in two hours. Moderate staleness already triggered a review through warning differences, but no severity cutoff for missing or severe age was defined.

### Code changes

Added targeted tests for the confirmed hazard defects before changing the implementation.

### Verification

- `/workspace/work/venv/bin/python --version`, `node --version` → Python 3.12.14 and Node 24.22.3. The default shell lacked the test tools. The existing project environment supplied them and passed `python -m pip check`.
- `/workspace/work/venv/bin/pytest -q` → 30 passed, with one upstream FastAPI/Starlette TestClient deprecation warning.
- `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris --ignore-missing-imports` → passed.
- `npm --prefix frontend run build` → TypeScript check and production build passed.
- `curl -fsS http://127.0.0.1:8765/health` and `POLARIS_URL=http://127.0.0.1:8765 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` → API healthy, 4 browser tests passed.
- Ran `synthetic_report()` with `polaris.evaluate.DATA` set to a temporary directory to preserve the tracked report. B1 and B2 both returned mean realized exposure of 2.7635389423, and observation strategies had zero measured regret benefit.
- `/workspace/work/venv/bin/pytest -q tests/test_engine_regressions.py` → four failures reproduced before repair.

### Scientific implications

The current research reports support separate synthetic, prescribed-forcing, archival observation-date, and availability-gated SIC-only claims. They provide no field validation of joint route decisions or collision probability.

### Remaining issues

Freshness policy, explicit absolute departure, update labeling, controlled coupling diagnostics and exact optimizer comparison still require implementation or verification.

### Next priority

Preserve missing members and decouple weather/current severity from iceberg assessment.

## Phase 1

### Phase completed

Phase 1 implemented the hazard, absolute departure, observation correction and freshness changes in the existing engine and dashboard.

### Root cause

The issue update mixed a track initialization correction with modeled drift. Direct perturbations of neighboring forecast positions separately created a maximum fixture step speed of 2.75 m/s before the repair. Availability and observation age also lacked distinct route rules.

### Code changes

- `polaris/hazard.py`, `quality.py`, `routing.py`, `api.py` and `configs/evidence.json` distinguish valid members, unavailable estimates, and route eligibility. Weather/current scope is explicit in the SIC-only replay.
- `polaris/scenarios.py` integrates autocorrelated velocity residuals. The large update is labeled as an observation correction in forecasts, traces, tests and the dashboard.
- `polaris/api.py` and `frontend/src/main.tsx` accept and present absolute UTC departures. Legacy `departure_hour` retains the documented initial-issue reference. Replanning reuses the original absolute departure.

### Verification

- `/workspace/work/venv/bin/pytest -q` → 46 passed after the numerical corrections, with one upstream deprecation warning.
- `npm --prefix frontend run build` → TypeScript and production build passed. Local offline Playwright run on port 8766 → 4 passed before the velocity-only correction.
- Before the fixes, all six departure contract checks and three of five freshness checks failed. All pass with the implementation.

### Scientific implications

A point estimate requires at least 75% valid joint members and describes those members only. Route scoring requires complete aligned members along the evaluated path. Moderate staleness triggers review. Severe or unavailable source age excludes cells under the evidence policy, while the conditional severity calculation remains unchanged. The thresholds are prototype policy settings.

### Remaining issues

The frozen archive cannot establish joint historical navigation benefit without matched contemporaneous iceberg targets and regional issue-time forcing. The route approximation and controlled ablations remain to be quantified under the revised engine.

### Next priority

Reproduce cached historical benchmarks and verify retained source provenance before expanding the synthetic experiments.

## Phase 2

### Phase completed

Phase 2 reproduced the cached source inputs and added explicit provenance to the forecast, hazard, scenario and route responses. Historical SIC-only replay checks the retained manifest, cube, file digest and cutoff before planning.

### Root cause

Historical forecasts and navigation use different evidence scopes. The retained post-season drift data and prescribed future reanalysis lack the vintage and exact matched targets needed for joint issue-time route verification.

### Code changes

- `issued_sic.py`, `historical_drift.py`, and `seaice_ml.py` can rerun metrics from retained files without new data retrieval.
- `retrospective_routes.py` reports the checked data vintage, test period, scope and endpoint evidence reasons.

### Verification

Reproduced the NRT issue-index SHA-256 `5f0f9b57b9829824fa40081d856e26d9441574467e6113c3972fd8661703de1b`. The cached prescribed hindcast reran with 11, 7, and 5 paired 24/48/72-hour endpoints. Cached CPU CNN inference reran with 24/72/168-hour MAE of 0.01657/0.03186/0.04594.

### Scientific implications

Held-out NRT SIC inputs were 6–11 days old under the retained publication metadata. All historical route attempts abstained under the demonstration's 120-hour SIC age gate. The previous SIC benchmark and route outputs are preserved. The additional abstentions characterize a specified policy on this archive.

### Remaining issues

The available records do not establish held-out joint SIC/iceberg navigation performance. The CNN remains a final-product archival benchmark. The physics result uses prescribed future forcing.

### Next priority

Measure route sensitivity to joint scenarios and quantify the optimizer against a small exhaustive reference.

## Phase 3

### Phase completed

The B0–B3 comparison was rerun with the repaired drift and hazard engine. Three controlled configurations varied member count, seed and departure. Seven stress cases compared hazard-only and evidence-aware routing. A separate two-action VOI control tested a regime signal, a weak proxy and independent high-variance noise.

### Root cause

The original coupling experiment reported identical realized exposure, which could reflect weak scenario dependence, the explored candidate set or route insensitivity. The original VOI comparison had zero baseline regret, leaving no measured regret to reduce.

### Code changes

`route_benchmarks.py` compares dependence, candidate counts, the same path under both pairings, realized exposure and evidence decisions. `voi.py` uses the same selection code for the corridor and separate mechanism check, with explicit observation cost and held-out outcomes.

### Verification

The versioned pipeline executed all runs. The primary B1 and B2 mean realized exposure remained 2.76354 severity-hours each. All three paired settings kept the same balanced route. Tail exposure changed by 0.00406 on the fixed B1 path in one setting. The evidence policy reduced unsupported selections from 3/7 to 0/7 while increasing abstentions from 1/7 to 3/7. The main corridor retained zero VOI regret improvement. The separate two-action simulation measured decision-aware regret reduction of 1.575 severity-hours per observation, with mean regret including costs of 0.3731.

### Scientific implications

The joint generator changes dependence. The tested corridor and candidate search provide no evidence of lower realized exposure from coupling. The evidence policy trades route availability for assessment coverage. The VOI result validates only the behavior of an exploratory mechanism in its controlled simulator.

### Remaining issues

Additional independent regions, realistic environments and observed route outcomes are needed to test applied benefit. Synthetic interval coverage is horizon-dependent. At nominal 80% the 48-hour SIC coverage was 58.3% and the 72-hour iceberg coverage was 54.2%.

### Next priority

Verify and quantify timed routing against an exact small reference graph.

## Phase 4

### Phase completed

Fixed multibin travel-time estimation and severity integration, then compared the approximate optimizer with exhaustive enumeration on a 3 × 5 timed graph.

### Root cause

The previous duration loop stopped after two adjustments even when the final arrival SIC implied another slowdown. Edge exposure used endpoints alone and could miss hazard in occupied intermediate forecast bins.

### Code changes

`routing.py` advances the arrival candidate until the predicted duration fits the schedule and integrates severity at occupied bins. Synthetic and historical verification reuse the integration weights on the frozen route times. Final CVaR uses the complete route loss vector for each coherent member.

### Verification

New regression tests reproduced both failures and passed after correction. Exhaustive enumeration found 137 feasible terminal paths. Every approximate objective matched the exact score on that fixture, yielding zero measured relative gap for fast, safer, fuel and balanced objectives. Existing checks cover fractional CVaR tails, A* versus Dijkstra for the scalar objective, moving iceberg clearance and replanning hysteresis.

### Scientific implications

The exhaustive reference covers its finite graph and shared edge assumptions. The general optimizer still explores a subset of possible paths on the regional grid.

### Remaining issues

The route model approximates vessel travel at two-hour resolution. Full-resolution navigation and larger exact stochastic reference problems remain outside the tested scope.

### Next priority

Verify the integrated dashboard, offline API and published evaluation files.

## Phase 5

### Phase completed

Integrated the repaired FastAPI engine with the existing React dashboard and its offline workflow. Forecasts and route results identify the dataset, model version, issue time and availability cutoff. The dashboard shows UTC departure, the observation correction, evidence status, route exposure and the revised research comparisons.

### Root cause

The UI previously sent a relative departure with an implicit epoch, and the historical and synthetic report views lacked the revised evidence and exact-routing outcomes. The browser replay test also needed to synchronize its result assertion with a completed replan request under concurrent evaluation load.

### Code changes

`frontend/src/main.tsx` submits absolute departures and identifies the iceberg observation correction. `Research.tsx` shows evidence and coupling sensitivity, including abstention and comparison gaps. The API emits structured abstention and replan events. The browser checks keep the decision and explanation assertions after verifying the real replan response.

### Verification

- `/workspace/work/venv/bin/pytest -q` → 58 passed with one upstream TestClient deprecation warning.
- `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris scripts/evaluate_revision.py --ignore-missing-imports` → passed.
- `npm --prefix frontend run build` → TypeScript check and production build passed.
- Mounted the built dashboard using `scripts/demo.sh` and tested the real environment, masked hazard, absolute departure, replan trace and exact benchmark endpoints over HTTP on port 8767.
- `POLARIS_URL=http://127.0.0.1:8767 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` → 5 passed, covering offline navigation and research, mobile layout, correction with an unchanged UTC departure, local API docs, and the download control.

### Scientific implications

The visual map distinguishes modeled environmental values and evidence status. Route timing stays fixed in UTC when forecast lead changes. The Research view labels which results use simulated, prescribed, archival or availability-gated data.

### Remaining issues

The application remains a regional, pre-departure research prototype. The available data do not support claims about operational route safety.

### Next priority

Publish the verified reports and deliver the revised source package.

## Phase 6

### Phase completed

Created the offline versioned pipeline and saved its artifacts under `data/evaluation/v2`. Preserved the archived baseline reports and the original synthetic report byte-for-byte.

### Root cause

The project had several independently runnable scripts but lacked a common manifest tying the output metrics to source digests, configuration and code version.

### Code changes

`scripts/evaluate_revision.py` stages outputs and writes its manifest after the recorded experiments finish. `configs/evaluation.json` records seeds, spans and comparison settings. The manifest captures configuration values and hashes, code version, split definitions, runtimes and checksums for 12 produced files.

### Verification

Executed `/workspace/work/venv/bin/python -m scripts.evaluate_revision` and repeated it with `--output /tmp/polaris-reference/repeat-v2`. The two runs matched in scientific JSON fields after excluding runtimes and file digests derived from them. CSV files matched byte-for-byte and the NetCDF datasets matched in coordinates, data and metadata. All 12 published artifact digests matched the manifest. The code used for computation is recorded as `baa4a2fe88392e9b5050099ad596f600e013efd4`.

### Scientific implications

The conclusions remain bounded by the test sets. Across three dependence settings the search generated three or four distinct candidate paths per method and selected identical balanced geometries. The archival CNN inference and prescribed drift metrics are reproducible from frozen inputs. The main corridor VOI result remains inconclusive.

### Remaining issues

Joint historical evaluation requires timestamped matched iceberg targets and eligible forcing at the study resolution. Availability is documented in the existing operational archive audit.

### Next priority

For a subsequent field-validation study, collect the missing issue-time data and evaluate geographically separate held-out corridors.

## Phase 8 integrated navigation and release audit

### Phase completed

Started from clean main at a5bddd6. Registration f512d0c preceded 60 new independent research-vessel voyages across 15 synthetic strata. Eleven matched settings generated 660 voyage logs. An exploratory ice-capable vessel comparison reused those worlds.

### Root cause

The full policy spent time awaiting evidence and observations. Holding cost combines local exposure, elapsed time and an explicit wait charge. In the acquisition ablation all eight requests increased net realized loss relative to S4. This confirms a cost under the registered simulation conditions. It does not identify a field-optimal acquisition price.

### Code changes

The integrated evaluator reuses the existing hazard fields, route search, sequential execution and finite observation model. A cache-scoped tail weight supports a ranking ablation. A fixed-path, digest-checked API endpoint exposes frozen decision histories. Independent audits check latest release, clock progression, continuous adjacent movement, exposure totals, switch counts and final state. Added performance and vessel sensitivity runners, an offline verification command, tests, source digests and seven reports.

### Verification

194 Python tests passed with five existing deprecation warnings. Ruff passed. Mypy reported zero issues across 34 source files under repository settings; untyped function bodies have limited checking. The frontend production build passed. Nine Playwright tests passed against the running egress-blocked backend. The new integrated endpoint returned HTTP 200. Phase 3 historical metrics and Phase 5 C2 results reproduced byte-for-byte. Exact feasibility agreed for 36/36 entries, production matched 30/32 feasible objectives and the worst relative gap remained 17.44%. The separate evidence-mask stress case retains a 20.48% gap. [Commands](PHASE8_REPRODUCTION_GUIDE.md)

### Scientific implications

Research-vessel S0 minus S5 mean loss was −0.8227 with a 95% interval of −0.9798 to −0.6699. Each system completed 58/60 voyages. Removing coupling tied S5 on all realized losses. The historical environmental ledger still has zero eligible strict joint cases and zero exact retrospective joint cases. The simulated acquisition service is the only acquisition interface evaluated in voyages. [Integrated comparison](PHASE8_END_TO_END_VALIDATION.md) · [Claims matrix](PHASE8_SCIENTIFIC_CLAIMS_MATRIX.md)

### Remaining issues

Scientific limits include uncertain operational calibration, absent clocked joint verification, unresolved candidate-search gaps, metadata conflicts and synthetic operating costs. Public hosting needs enforceable time and resource limits, session handling, current advisory review and deployment rehearsal. [Release classification](PHASE8_RELEASE_READINESS.md)

### Next priority

Proceed to a Phase 9 offline demonstration with paired policy comparisons and explicit evidence provenance. Keep active acquisition experimental.

## Phase 9 dashboard and deployment verification

Integrated the synthetic navigation planner, pre-departure observation scoring and Phase 8 voyage replay in the existing React and FastAPI application. Playback renders archived state transitions, evidence warnings and simulated acquisition outcomes. The planner now includes deterministic pairing, keyboard map inspection, pan and opacity, uncertainty spread, provenance and route export.

The production build, 194 Python tests, Ruff, mypy and 13 egress-blocked browser tests passed. All 42 catalog responses were verified. The complete Phase 8 verifier reproduced the frozen results and historical metrics. Docker Compose configuration passed. The managed Docker layer store exhausted disk during the image build, leaving container startup unverified.

Phase 10 priorities are a fresh container start and venue rehearsal. If external hosting is required, verify ingress, deadlines, access controls, advisory freshness and resource limits on the intended host. Forecast calibration and strict joint historical route validation remain unresolved. [Phase 9 verification](PHASE9_RELEASE_READINESS.md)
