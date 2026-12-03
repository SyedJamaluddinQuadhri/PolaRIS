# Final verification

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
