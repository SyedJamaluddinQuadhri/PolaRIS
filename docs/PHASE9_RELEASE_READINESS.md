# Phase 9 release readiness

**Ready for a local SIH research demonstration on the tested stack.** Use the same-origin package and the frozen scenario selector. Public hosting and a fresh container startup remain unverified.

| Check | Executed command or workflow | Result |
|---|---|---|
| Python and API integration | pytest -q | 194 passed. One Starlette and four pyproj deprecation warnings. |
| Python lint | ruff check . | Passed. |
| Python typing | mypy --explicit-package-bases --ignore-missing-imports polaris | No issues across 30 source files. Untyped bodies have default coverage. |
| Production frontend | npm --prefix frontend run build | Passed TypeScript and Vite production build. |
| Browser and offline server | POLARIS_PORT=8787 python -m scripts.verify_offline_demo, then POLARIS_URL=http://127.0.0.1:8787 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test | 13 passed. First run found two narrow-layout overflows. Both passed after moving navigation to its own row on phones. No separate frontend unit runner is configured. |
| Demo catalog | FastAPI TestClient GET /validation/integrated/{episode}/S0–S5 for episode IDs 0, 12, 16, 20, 22, 36 and 49 | 42 responses returned 200 and shared the correct seed within each episode. |
| Scientific regression | python -m scripts.verify_integrated --output /tmp/p9-science | 79 input digests verified. Reproduced the Phase 8 voyage summary and ledger, ice-capable results and historical metrics byte-for-byte. The 60 focused tests passed. Exact feasibility agreed for 36/36 comparisons and the worst gap remained 17.44%. |
| Docker configuration | docker compose config -q | Passed. |
| Docker image | docker compose build | Failed in the managed vfs layer store with no space left on device. Startup of the new image could not be verified. |
| Dependency consistency | pip check and npm --prefix frontend audit --offline --json | Python requirements were consistent. npm listed zero offline advisories. A current online advisory check remains outstanding. |

Working features include vessel-specific planning, route export, projected SIC and iceberg display, uncertainty and provenance, pre-departure updates, server-scored observation options and replay to arrival or recorded termination. Playwright checks the reported loss against the actual backend response. The observation service is simulated, and the replay does not accept interventions that change a frozen episode.

Phase 10 needs a clean container build on a host with space, a rehearsal on the presentation hardware, and deployment checks for access controls, deadlines, route-session restart behavior and sustained traffic if external hosting is required. Scientific blockers remain zero strict joint historical route cases, unresolved operational forecast calibration and quantified routing gaps. The December 3 reservation stays separate. [Deployment](PHASE9_DEPLOYMENT_GUIDE.md) · [Scientific claims](PHASE8_SCIENTIFIC_CLAIMS_MATRIX.md)
