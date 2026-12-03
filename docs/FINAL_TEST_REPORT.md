# Final verification

## Final SIH verification rerun

Base revision `0db633e`, Linux x86-64, Python 3.12. The production frontend was served by the real FastAPI process on loopback. The scientific environment already contained the required packages.

| Executed command | Result |
|---|---|
| `python -m pip install -r requirements-research.txt` and `python -m pip check` | CPU PyTorch 2.10.0+cpu already satisfied. No broken requirements. Confirmed numcodecs 0.16.5, h5netcdf 1.7.3 and h5py 3.16.0. |
| `pytest -q` | 194 passed, zero skipped. Five deprecation warnings from Starlette/httpx and pyproj/NumPy. |
| `ruff check .` | Passed. |
| `mypy --cache-dir=/dev/null polaris --ignore-missing-imports` | Passed across 30 files. Four notes on untyped function bodies. |
| `npm --prefix frontend run build` | TypeScript, Vite and local API documentation assets built. |
| `POLARIS_PORT=8790 python -m scripts.verify_offline_demo` | Backend started after its TCP/UDP egress probes were blocked. |
| `POLARIS_URL=http://127.0.0.1:8790 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test -- -g 'recovers when'` | New regression failed on the original build. An initial HTTP 503 left a perpetual route-computation notice. |
| `POLARIS_URL=http://127.0.0.1:8790 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test` | After repair and rebuild, 15 passed in 26.9 seconds, zero skipped. Includes real HTTP contract checks, forecast retry, vessel and map controls, replanning, VOI, voyage completion, reset and failure paths. No separate frontend unit suite is configured. |
| `python -m scripts.verify_integrated --output /tmp/polaris-finalqa` | Verified 79 input hashes, reproduced frozen historical and simulation results, 60 focused tests passed. Exact feasibility matched 36/36, objective matched 30/32 feasible comparisons, worst relative gap 17.44%. |
| `docker compose config -q`, `docker compose build`, `docker compose up -d`, `docker compose ps` | Configuration passed. Build and startup both failed with “no space left on device” in the Docker vfs layer store. No running Compose service or verified container health check. |

Requested each of the seven catalog episodes (0, 12, 16, 20, 22, 36, 49) twice for each policy S0–S5 via `GET /validation/integrated/{episode}/{policy}`. All 42 pairs had identical response bytes and nonempty voyage events. The six demonstration workflows and their replay controls are described in the [scenario guide](PHASE9_DEMO_SCENARIOS.md). Browser tests include simulated outages for error handling. Normal route, forecast, acquisition scoring and voyage requests used the backend.

Reviewed the editable slide text, final claims register, README and demo guide against the verified results. The synthetic primary contrast was S0 minus S5 −0.8227 proxy loss units (95% interval −0.9798 to −0.6699). The strict joint historical case count remains zero. The six-minute spoken rehearsal on venue equipment remains open.

## Original release verification

| Command | Result |
|---|---|
| pytest -q | 194 passed; five existing dependency deprecation warnings, no skips. The first run hit disk exhaustion in 12 tests; the complete repeat passed after clearing the generated mypy cache. |
| ruff check . | Passed. |
| mypy --cache-dir=/dev/null polaris --ignore-missing-imports | Passed across 30 files. Default checking excludes bodies of untyped functions. |
| npm --prefix frontend run build | TypeScript and Vite passed. JS 241.97 kB, gzip 75.50 kB. |
| POLARIS_PORT=8790 python -m scripts.verify_offline_demo | Backend TCP and UDP egress checks passed. Served dashboard and real API. |
| POLARIS_URL=http://127.0.0.1:8790 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test | 14 browser tests passed. Four viewport widths, keyboard map inspector, export, refresh, failure recovery, acquisition and termination. Initial browser test-results directory creation hit disk exhaustion; retry passed. No separate frontend unit framework is configured. |
| python -m scripts.verify_integrated --output /tmp/p10-final | 79 input hashes verified; 60 focused tests passed; frozen synthetic and historical outputs reproduced. Feasibility agreement 36/36. Candidate ranking matched 30/32 feasible exact objectives. |
| npm --prefix frontend audit --json --fetch-retries=0 | Registry returned zero listed advisories. |
| docker compose config -q; docker compose build | Config passed; image layer registration failed with no space left on device. Container startup unverified. |

A separate source extraction installed the editable Python demo/dev dependencies and npm lockfile and built the frontend. Running full scientific tests with only the demo/dev dependencies failed collection for three modules requiring PyTorch. The optional CPU research dependency and install command are documented in the final developer guide.

Linux x86-64, CPU and library details are in the [environment record](../data/evaluation/scientific_validation/integrated/environment.json). On one local cold API run, readiness took 1.61 s. Forecast retrieval took 50 ms, route computation 668 ms, replanning 1,887 ms and VOI 628 ms. The run also read all 42 catalog responses. The browser test duration includes automated control interactions; the six-minute script is a presentation timing budget. Screen-reader testing by users and public-host load testing remain outstanding.
