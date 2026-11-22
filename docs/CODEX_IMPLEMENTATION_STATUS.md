# PolaRIS implementation status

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
