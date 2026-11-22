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
./scripts/demo.sh
```

Open http://127.0.0.1:8765 for the dashboard or http://127.0.0.1:8765/docs for the typed API. After installation and the frontend build, the dashboard, API documentation, data, scenario blocks, and metric reports run without external network calls. A source bundle may already include the built frontend.

Docker is an alternative. Build once with `docker compose build` and start with `docker compose up`. The service is bound to the host loopback interface.

## Verify and reproduce

```sh
pytest -q
ruff check .
mypy polaris --ignore-missing-imports
npm --prefix frontend run build
POLARIS_URL=http://127.0.0.1:8765 npm --prefix frontend test
```

Install Playwright Chromium before browser tests with `npx --prefix frontend playwright install chromium`, or point `POLARIS_CHROMIUM` at an existing compatible Chromium executable. Keep the demo running while the tests execute. Browser tests block all requests outside the local demo origin.

```sh
python -m scripts.evaluate_revision --output /tmp/polaris-evaluation-v2
```

This offline pipeline validates the cached issue-time SIC inputs, recomputes the historical forecast and drift comparisons, and runs the synthetic ablations, evidence stress tests, exhaustive routing control, replanning and exploratory observation experiments. CPU PyTorch also enables frozen-checkpoint CNN evaluation. For an exported source bundle, add `--code-version` using the code revision in the bundled [evaluation manifest](data/evaluation/v2/manifest.json). Running without `--output` refreshes the versioned evaluation directory. The original baseline reports remain in `data/archive` and `data/synthetic_metrics.json`.

The commands below rebuild individual datasets or run their original workflows. They may download sources or regenerate files in the archive.

```sh
python -m scripts.build_archive
python -m scripts.fetch_public_forcing
python -m scripts.evaluate_prescribed
python -m scripts.evaluate_issued_sic
python -m scripts.evaluate_nrt_routes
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
