# PolaRIS Phase 7 engineering and scientific readiness

**Verified for a native offline SIH demonstration · 22 November 2026.** The tested candidate uses the working tree based on `4533dc89726f6a64d268a2247e9b00d29016540e`, including Phases 2–6. The demo uses locally bundled synthetic navigation inputs and cached research reports. PolaRIS is an Antarctic navigation research prototype.

## Component classification

| Component | Classification | Evidence and limits |
|---|---|---|
| Python package and FastAPI | Verified working | Editable install and dependency check succeeded. 101 tests passed. Live HTTP checks exercised forecasts, scenarios, evidence, hazard and environment, route creation and retrieval, replanning, report retrieval and hypothetical observation valuation. Invalid inputs, missing resources and conflicts returned the expected 422, 404 and 409 responses. |
| Frontend build and navigation | Verified working | Build succeeded. Chromium exercised both vessels, independent and coupled scenarios, all five map layers, the forecast timeline, the iceberg toggle, route alternatives, and three replay events. Mobile layout was checked at 390 × 844. |
| Frontend and backend agreement | Verified working | Browser assertions matched all four route-table rows and replanning CVaR against the live backend, checked absolute departure across forecast issues, and matched the map inspector and timeline to live environment responses. |
| Offline execution and API docs | Verified working | The backend rejected TCP and UDP egress probes under a Linux syscall filter. All browser flows blocked and checked for external requests. Local dashboard, data, reports and Swagger UI completed without attempted external page requests. |
| Provenance and report presentation | Verified working | The dashboard identifies synthetic navigation and timeline forecasts. Research distinguishes archival observation dates, prescribed forcing, issue-time vintages, SIC-only route replay and synthetic fixtures. The view identifies these as frozen v2 reports. |
| Source package download | Verified working | The mobile link was checked with the feature enabled. A live instance served a configured ZIP fixture byte-for-byte. The default unconfigured instance returned HTTP 404 for the download endpoint. |
| Lightweight CI | Partially validated | GitHub Actions workflow is present for Python checks, production build, Chromium and guarded offline smoke tests. Equivalent commands passed locally. The hosted workflow is awaiting its first run. |
| Docker and Compose | Partially validated | Dockerfile checks and Compose configuration passed. Actual image build and startup attempts hit the host's rootless Docker `vfs` storage limit. |
| Archived and controlled experiment reproduction | Verified working | The current full v2 pipeline ran including CNN inference. Nine Phase 2–6 scientific artifacts were byte-identical to their stored versions. Runtime output varies by run. |
| Historical SIC and iceberg validation | Partially validated | Historical SIC experiments and prescribed-forcing drift are reproducible. The original midnight replay had 78 abstentions. The fixed release-aligned schedule verified 14 SIC-only route decisions across two objectives for one corridor. |
| Historical joint navigation and operational performance | Unverified | Matched issue-time iceberg targets and realized navigation outcomes are unavailable for joint validation. There is no incident-based hazard or acquisition-cost calibration. |

### Defect corrected

At forecast lead 24, the observed SIC overlay colored the map from the observation but the inspector used the forecast. For row 7, column 13, the UI showed 52.8% when the observed value was 53.4%. The inspector now reads the selected SIC layer and labels the source explicitly. The failing browser check passed after the correction. Phase 7 found no open application defect in the verified workflows.

## Commands and results

The verification host ran Linux with Python 3.12.14, Node 24.22.3, npm 11.19.1, Chromium 156.0.8078.79, Docker 29.9.2 and Compose 2.40.3. Python commands below used the existing project environment at `/workspace/work/venv`. Activate an equivalent environment when reproducing the checks.

| Command or procedure | Result |
|---|---|
| `python -m pip install -e '.[dev]'` with a local pip cache, then `python -m pip check` | Editable install succeeded and pip reported no broken requirements. This used the available dependency environment. |
| `npm --prefix "$stage" ci --offline --cache /tmp/polaris-phase1.Zfif8D/npm-cache` with the two frontend manifest files copied to a fresh temporary directory | Clean lockfile installation of 73 packages from the cache. npm printed an install-script notice. |
| `pytest -q` | 101 passed. The existing upstream Starlette TestClient deprecation warning was reported. |
| `ruff check .` and `mypy polaris scripts/verify_offline_demo.py --ignore-missing-imports` | Both passed. mypy checked 25 source files. |
| `npm --prefix frontend run build` | TypeScript and production build passed after the inspector correction. Swagger UI assets were copied locally. |
| `POLARIS_PORT=8773 POLARIS_PYTHON=/workspace/work/venv/bin/python /workspace/work/venv/bin/python -m scripts.verify_offline_demo` | TCP and UDP probes were blocked. Uvicorn started on loopback and served the built dashboard. |
| `POLARIS_URL=http://127.0.0.1:8773 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` | 9 passed, with two live API suites and seven browser workflows. |
| `docker build --check -f docker/Dockerfile .` and `docker compose config --quiet` | Passed. The Compose port is published only on host loopback. |
| `docker build --progress=plain -t polaris-demo:phase7 -f docker/Dockerfile .` and `docker run --rm --network none --entrypoint python polaris-demo:local -c 'from importlib.metadata import version; print(version("polaris-navigation")); print(version("fastapi"))'` | Both blocked with `no space left on device` while copying Docker VFS layers. The second command was a fallback using the previously cached image. |
| `git diff --check` and `git diff --exit-code -- data/archive data/evaluation data/synthetic_metrics.json` | Passed. Frozen data and scientific outputs were preserved. |

The browser suite uses HTTP loopback. In the verified run, the Uvicorn process inherited the syscall restrictions and Chromium request routing failed tests on any off-origin resource or JavaScript exception. Routine launch with `./scripts/demo.sh` serves the same application. The verifier requires Linux and libseccomp and can be used for the offline rehearsal.

## Reproduction commands and comparisons

```sh
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 python -m scripts.evaluate_revision --output /tmp/polaris-phase7-v2
python -m scripts.evaluate_nrt_routes --output /tmp/polaris-phase7/phase2
python -m scripts.evaluate_forecast_calibration --output /tmp/polaris-phase7/phase3
python -m scripts.evaluate_coupling_ablation --output /tmp/polaris-phase7/phase4
python -m scripts.evaluate_evidence_routing --output /tmp/polaris-phase7/phase5
python -m scripts.evaluate_voi_ablation --output /tmp/polaris-phase7/phase6
```

The main pipeline completed all eight evaluation groups, including the optional frozen temporal CNN with CPU PyTorch 2.10.0. Seven scientific JSON reports matched the frozen v2 reports after excluding run and runtime metadata. Two CSVs and the NetCDF error map matched byte-for-byte. The historical route summary and 78 outcomes matched the frozen baseline. Phase 2 added case diagnostics and release-schedule metadata to that report, so its two files differ from the original v2 format. The four regenerated Phase 2 artifacts matched the corresponding Phase 2 versions byte-for-byte.

Phase 3 calibration, Phase 4 coupling, both Phase 5 evidence and routing reports, and Phase 6 VOI matched their stored scientific JSON byte-for-byte. The separately recorded Phase 6 runtime and v2 manifest timings are performance measurements and were excluded from exact comparison.

## Research limits and remaining blockers

- **Docker host capacity.** A build and a launch require sufficient writable space for the Docker data directory. Use the verified native installation for the demonstration. Docker support remains configuration-validated in this phase.
- **Hosted CI and venue hardware.** The workflow ran through equivalent commands on the verification host. A hosted GitHub run and a rehearsal on the presentation machine are still pending. Chromium, one viewport for mobile, and the listed runtime versions define the tested platform scope.
- **Joint historical benchmark.** The supplied archive supports the SIC-only pilot and the prescribed-forcing iceberg hindcast. Joint operational evaluation requires matched issue-time iceberg observations and independent route outcomes. SIC interval coverage remains imperfect, and the small iceberg samples limit calibration conclusions. [Historical replay](historical_route_validation.md) · [Forecast calibration](forecast_calibration.md)
- **Risk-sensitive route approximation.** Controlled coupling changed the chosen route in one of 72 matched comparisons. In the Phase 5 bounded exact cases, the largest objective gap was 45.91%. The evidence gate eliminated unsupported selections at the cost of more synthetic abstentions. These stress cases measure behavior under the specified assumptions. [Coupling](coupled_uncertainty.md) · [Evidence ablation](evidence_quality_ablation.md) · [Routing correctness](routing_correctness.md)
- **Exploratory C3.** The original corridor had zero VOI regret reduction. Benefits in the controlled routes depend on simulated measurements and costs. [VOI evaluation](decision_aware_information.md)

## Changed files

- `frontend/src/main.tsx` and `frontend/src/Research.tsx` correct the SIC display and identify the scope of the research snapshot.
- `frontend/playwright.config.ts`, `frontend/tests/replay.spec.ts` and `frontend/tests/api.spec.ts` cover offline requests, live API validation, and backend-to-browser consistency.
- `.github/workflows/verify.yml` and `scripts/verify_offline_demo.py` add repeatable CI and Linux offline verification.
- `README.md`, `docs/demo.md`, `docs/CODEX_IMPLEMENTATION_STATUS.md`, and this report document the tested path and remaining limits.
