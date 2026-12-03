# PolaRIS

PolaRIS is a regional Antarctic decision-support research prototype for Smart India Hackathon 2026, SIH26059. It connects sea-ice and iceberg scenario members to vessel-specific time-dependent hazard, route-level expected and tail exposure, evidence-aware route planning, and pre-departure updates.

The command center runs a clearly labeled synthetic Weddell Sea corridor. The Research view includes outcomes from a separate real-data retrospective benchmark. The prototype and its illustrative vessel profiles carry no operational certification. PolaRIS is a project title. IMO POLARIS is the Polar Operational Limit Assessment Risk Indexing System.

## Run the offline demonstration

Install once with Python 3.12 and Node.js 22.12 or later.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
npm --prefix frontend ci
npm --prefix frontend run build
sh scripts/demo.sh
```

Open http://127.0.0.1:8765 for the dashboard or http://127.0.0.1:8765/docs for the typed API. After installation and the frontend build, the dashboard, API documentation, data, scenario blocks, and metric reports run without external network calls. A source bundle may already include the built frontend.

Docker is an alternative where sufficient build storage is available. Build while online with `docker compose build`, then start the local image with `docker compose up --no-build --pull never`. The service is bound to the host loopback interface.

## Verify and reproduce

For the full suite on Linux x86-64, install the CPU research dependencies in the activated environment with `python -m pip install -r requirements-research.txt`.

```sh
pytest -q
ruff check .
mypy --cache-dir=/dev/null polaris --ignore-missing-imports
npm --prefix frontend run build
POLARIS_URL=http://127.0.0.1:8765 npm --prefix frontend test
```

Install Playwright Chromium before browser tests with `npx --prefix frontend playwright install chromium`, or point `POLARIS_CHROMIUM` at an existing compatible Chromium executable. Keep the demo running while the tests execute. Browser tests block all requests outside the local demo origin.

On Linux with `libseccomp.so.2` installed, `python -m scripts.verify_offline_demo` starts the same demo after checking that outbound TCP and UDP are blocked. Run Playwright against that instance to verify the browser and server offline together. [Phase 7 readiness report](docs/phase7_readiness.md)

```sh
python -m scripts.evaluate_revision --output /tmp/polaris-evaluation-v2
```

This offline pipeline validates the cached issue-time SIC inputs, recomputes the historical forecast and drift comparisons, and runs the synthetic ablations, evidence stress tests, exhaustive routing control, replanning and exploratory observation experiments. CPU PyTorch also enables frozen-checkpoint CNN evaluation. For an exported source bundle, add `--code-version` using the code revision in the bundled [evaluation manifest](data/evaluation/v2/manifest.json). Running without `--output` refreshes the versioned evaluation directory. The original baseline reports remain in `data/archive` and `data/synthetic_metrics.json`.

Run the historical route diagnostics independently with `python -m scripts.evaluate_nrt_routes --output /tmp/polaris-phase2`. It compares the original midnight schedule with a schedule fitted to verified training releases. [Historical route validation](docs/historical_route_validation.md)

Run the held-out SIC interval comparison with `python -m scripts.evaluate_forecast_calibration --output /tmp/polaris-calibration`. It reproduces the frozen baseline and fits the experimental intervals using labels available by the first test issue. [Forecast calibration report](docs/forecast_calibration.md)

Run the synthetic C1 comparison with `python -m scripts.evaluate_coupling_ablation --output /tmp/polaris-c1`. It matches forecast marginals and compares route choices across vessels and CVaR weights using shared held-out blocks. [Coupled uncertainty findings](docs/coupled_uncertainty.md)

Run the C2 synthetic ablation and small-grid routing references with `python -m scripts.evaluate_evidence_routing --output /tmp/polaris-phase5`. It compares observation-evidence policies on shared simulated realizations and measures objective gaps against exhaustive search. [Evidence-quality ablation](docs/evidence_quality_ablation.md) · [Routing correctness](docs/routing_correctness.md)

Run the exploratory C3 comparison with `python -m scripts.evaluate_voi_ablation --output /tmp/polaris-phase6`. It reproduces the original corridor’s zero-regret result and tests single-reading acquisition on held-out synthetic route decisions. [Decision-aware value of information](docs/decision_aware_information.md)

The commands below rebuild individual datasets or run their original workflows. They may download sources or regenerate files in the archive.

```sh
python -m scripts.build_archive
python -m scripts.fetch_public_forcing
python -m scripts.evaluate_prescribed
python -m scripts.evaluate_issued_sic
python -m scripts.audit_operational_archive
# Optional CPU PyTorch training, with PyTorch installed separately
python -m scripts.train_seaice
```

`data/archive` contains the frozen NetCDF feature cube, position reports, temporal splits, spatial error map, checksummed manifests, baseline metrics, and the compact optional CNN checkpoint. The NOAA/NSIDC and BYU raw archives are downloaded on demand and verified by checksum on reuse. The research tab also includes a 2023 ERA5/GLORYS iceberg hindcast and an availability-gated 2026 SIC replay. The source, product and case manifests record the vintages, digests and exclusions. The public forcing download uses bounded regional output and may transfer several hundred megabytes of native chunks.

## Route timestamp contract

Send an absolute `departure_time` to `POST /route/optimize` and `POST /observations/value`, for example `"2024-09-15T16:00:00Z"`. Timezone offsets are normalized to UTC. The departure must align with the selected issue's two-hour forecast grid. Each timed waypoint gives the absolute environmental evaluation time and lead hours after that issue. Pre-departure replanning retains the absolute departure. Legacy `departure_hour` continues to mean hours after `2024-09-15T12:00:00Z`. Supply one departure field.

| Workstream | Implementation |
|---|---|
| Requirements and assumptions | [Traceability matrix](docs/requirements.md), [methods](docs/methods.md), [implementation record](docs/implementation.md) |
| Source inventory | [Products, availability, retrieval commands](docs/sources.md) |
| Demo | [Five-minute presenter guide](docs/demo.md) |
| Updated verification | [Implementation status and verification](docs/CODEX_IMPLEMENTATION_STATUS.md), [versioned experiment outputs](data/evaluation/v2) |
| Scientific modules | `polaris/data.py`, `forecast.py`, `scenarios.py`, `quality.py`, `hazard.py`, `routing.py`, `decision.py`, `voi.py` |
| API and dashboard | `polaris/api.py`, `frontend/src` |

## Phase 9 dashboard

Open **Navigation** for vessel-aware planning and pre-departure observation scoring. Use **Voyage replay** to play a fixed backend episode and compare all six navigation policies on the same synthetic world. The **Research** view presents archived metrics with their evidence labels.

[Dashboard guide](docs/PHASE9_DASHBOARD_GUIDE.md) · [SIH demo scenarios](docs/PHASE9_DEMO_SCENARIOS.md) · [Deployment](docs/PHASE9_DEPLOYMENT_GUIDE.md) · [Release verification](docs/PHASE9_RELEASE_READINESS.md)

## SIH final release

The local demonstration release is **v1.0.0-sih**. Open the [six-minute walkthrough](docs/SIH_DEMO_SCRIPT.md), [editable technical presentation](docs/PolaRIS_SIH_Presentation.pptx) or [final project report](docs/FINAL_PROJECT_REPORT.md). The [test ledger](docs/FINAL_TEST_REPORT.md) and [claims register](docs/FINAL_SCIENTIFIC_VALIDATION_SUMMARY.md) document the distinction between verified software behavior and historical evidence. The full research test suite requires CPU PyTorch in addition to demo dependencies. [Developer setup](docs/FINAL_DEVELOPER_GUIDE.md)

For data attribution and provider terms see [source records](docs/sources.md). The repository does not declare a project-wide software license.
