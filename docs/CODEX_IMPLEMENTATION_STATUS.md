# PolaRIS implementation status

## Phase completed

Phase 0 established the baseline at revision `3800c0f` on a clean `main`. The two supplied PDFs and the existing source, configuration, and reports were reviewed. The separate independent audit Markdown and standalone regression file were unavailable in the workspace. The engineering prompt's findings are being reproduced independently. The existing repository is the source of record.

| Area | Inputs and outputs | Baseline implementation |
| --- | --- | --- |
| Ingestion | NOAA/NSIDC SIC, USNIC/BYU iceberg reports, scatterometer and public wind/current products → EPSG:3031 arrays, masks, source cutoffs and split manifests | `data.py`, `forcing.py`, `public_forcing.py`, archive scripts. Frozen regional files and checksummed source inventory under `data/archive`. |
| Forecasts and calibration | Observed SIC, prior track positions, and forcing where applicable → persistence, temporal CNN and physics/constant-velocity drift forecasts, interval and displacement metrics | `forecast.py`, `seaice_ml.py`, `issued_sic.py`, `historical_drift.py`. Frozen CNN checkpoint and benchmark only. |
| Scenarios, hazard and evidence | Time-split residual blocks and synthetic issue snapshots → coherent members, vessel severity, constraints and categorical evidence | `scenarios.py`, `hazard.py`, `quality.py`. Scenario generation works. Hazard missing-member and forcing defects confirmed. |
| Routing and decision | Time-expanded vessel graph and per-member exposure → multi-objective candidate routes, full-route CVaR, constrained replay and replanning trace | `routing.py`, `decision.py`, `voi.py`. Approximate candidate search with hysteresis. |
| Application | Scenario selections, forecast issue and route requests → typed JSON, local dashboard and bundled documentation | `api.py`, `frontend/src`. Existing FastAPI and React app works offline after setup. |
| Evaluation and tests | Frozen data or held-out simulator blocks → forecast reports, route ablations and regression checks | `evaluate.py`, `retrospective_routes.py`, `scripts/`, `tests/`, `frontend/tests/`. Historical route replay currently assesses SIC only. |

## Root cause

- `hazard.field` replaced missing SIC with zero and averaged invalid members into event frequency.
- The iceberg-assessment branch also controlled wind and current severity, including for callers that disabled only iceberg assessment.
- The departure integer is implicitly relative to the initial demo issue. The update shifts initial track position by 100 projected km in two hours. Moderate staleness already triggered a review through warning differences, but no severity cutoff for missing or severe age was defined.

## Code changes

Added targeted tests for the confirmed hazard defects before changing the implementation.

## Verification

- `/workspace/work/venv/bin/python --version`, `node --version` → Python 3.12.14 and Node 24.22.3. The default shell lacked the test tools. The existing project environment supplied them and passed `python -m pip check`.
- `/workspace/work/venv/bin/pytest -q` → 30 passed, with one upstream FastAPI/Starlette TestClient deprecation warning.
- `/workspace/work/venv/bin/ruff check .` and `/workspace/work/venv/bin/mypy polaris --ignore-missing-imports` → passed.
- `npm --prefix frontend run build` → TypeScript check and production build passed.
- `curl -fsS http://127.0.0.1:8765/health` and `POLARIS_URL=http://127.0.0.1:8765 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` → API healthy, 4 browser tests passed.
- Ran `synthetic_report()` with `polaris.evaluate.DATA` set to a temporary directory to preserve the tracked report. B1 and B2 both returned mean realized exposure of 2.7635389423, and observation strategies had zero measured regret benefit.
- `/workspace/work/venv/bin/pytest -q tests/test_engine_regressions.py` → four failures reproduced before repair.

## Scientific implications

The current research reports support separate synthetic, prescribed-forcing, archival observation-date, and availability-gated SIC-only claims. They provide no field validation of joint route decisions or collision probability.

## Remaining issues

Freshness policy, explicit absolute departure, update labeling, controlled coupling diagnostics and exact optimizer comparison still require implementation or verification.

## Next priority

Preserve missing members and decouple weather/current severity from iceberg assessment.

## Phase completed

Phase 1 implemented the hazard, absolute departure, observation correction and freshness changes in the existing engine and dashboard.

## Root cause

The issue update mixed a track initialization correction with modeled drift. Direct perturbations of neighboring forecast positions separately created a maximum fixture step speed of 2.75 m/s before the repair. Availability and observation age also lacked distinct route rules.

## Code changes

- `polaris/hazard.py`, `quality.py`, `routing.py`, `api.py` and `configs/evidence.json` distinguish valid members, unavailable estimates, and route eligibility. Weather/current scope is explicit in the SIC-only replay.
- `polaris/scenarios.py` integrates autocorrelated velocity residuals. The large update is labeled as an observation correction in forecasts, traces, tests and the dashboard.
- `polaris/api.py` and `frontend/src/main.tsx` accept and present absolute UTC departures. Legacy `departure_hour` retains the documented initial-issue reference. Replanning reuses the original absolute departure.

## Verification

- `/workspace/work/venv/bin/pytest -q` → 46 passed after the numerical corrections, with one upstream deprecation warning.
- `npm --prefix frontend run build` → TypeScript and production build passed. Local offline Playwright run on port 8766 → 4 passed before the velocity-only correction.
- Before the fixes, all six departure contract checks and three of five freshness checks failed. All pass with the implementation.

## Scientific implications

A point estimate requires at least 75% valid joint members and describes those members only. Route scoring requires complete aligned members along the evaluated path. Moderate staleness triggers review. Severe or unavailable source age excludes cells under the evidence policy, while the conditional severity calculation remains unchanged. The thresholds are prototype policy settings.

## Remaining issues

The frozen archive cannot establish joint historical navigation benefit without matched contemporaneous iceberg targets and regional issue-time forcing. The route approximation and controlled ablations remain to be quantified under the revised engine.

## Next priority

Reproduce cached historical benchmarks and verify retained source provenance before expanding the synthetic experiments.
