# Implementation record

| Phase | Repository result | Check |
|---|---|---|
| Scientific specification and feasibility | Requirements matrix, assumptions, region and vessel configurations, source inventory | Both project PDFs reviewed. Archived and synthetic provenance categories frozen before comparison. |
| Data engineering | Projected NetCDF cube, missingness and QA, source digests, USNIC track table, replay index, embargoed splits, forcing adapter | 76 regional daily SIC inputs and 47 original USNIC reports from nine named icebergs. Tests verify masks, units, source checksums, and the issue-time cutoff. |
| Forecasts and uncertainty | SIC persistence, CPU temporal CNN, iceberg constant velocity and simulated physics drift, interval/region diagnostics, independent and coupled block ensembles | Historical SIC and weekly iceberg results plus labeled fixture coverage. |
| Navigation and decisions | Per-vessel 4-D hazard, quality gate, time-indexed A*, whole-route CVaR, four objectives, pre-departure updates, counterfactual trace and exploratory VOI | Tests verify edge timing, buffer, coastline geometry, member alignment, unsupported-corridor behavior, route retention and switching. |
| Command center | Typed FastAPI, projected React dashboard, frozen data, local startup script and Docker build | Python unit/integration tests, static checks, frontend build and browser smoke tests. |

## Frozen results

- SIC persistence held-out MAE was 1.55, 2.79, and 3.81 percentage points at 24, 72, and 168 hours. The corresponding temporal CNN errors were 1.66, 3.19, and 4.59 percentage points. Persistence remains the benchmark baseline.
- The short-horizon USNIC targets had zero matched cases. At 168 h, the three available exact held-out reports had mean final displacement error of 6.27 projected km. No 168 h validation matches were available for positional uncertainty.
- B1 and B2 chose the same balanced route, with mean realized exposure 2.764 severity-hours and no paired exposure difference. B2's energy and variogram scores were slightly worse on this fixture.
- B3 excluded the withheld-SIC corridor, while B2 selected it under its ablation policy. The synthetic stale event flagged deteriorated evidence. Tracked-iceberg and withheld-evidence events exercised both route retention and switching depending on the selected objective.
- The exploratory VOI policy requested zero acquisitions given the configured costs. All four policies had zero held-out regret on the supplied candidate opportunity set. This result gives no evidence of a VOI benefit.
- The archived data do not establish historical route outcomes. The hazard proxies, venue choice, and package versions are recorded as prototype engineering decisions.

## Reproduction gates

- Python: `pytest -q` ran 21 tests successfully. The installed Starlette TestClient emitted an HTTPX dependency deprecation notice.
- Static checks: `ruff check .` and `mypy polaris --ignore-missing-imports`.
- Browser: TypeScript/Vite build and two Playwright workflows on desktop and mobile. Out-of-origin requests were blocked for the navigation, update, and research flow.
- The managed Docker build needed its HTTPS proxy CA mounted as a temporary BuildKit secret. No proxy certificate was included in the source or image.

## Remaining validation

Obtain authenticated ERA5 and GLORYS12V1 subsets and an archived issue-time availability record. Select additional periods with denser tracked positions for matched short-lead error. Evaluate physics drift on archived forcing and calibrate coupled scenarios using independent regions and times. Real-world H1–H5 claims require held-out navigation-decision evaluations beyond this pilot. The exploratory VOI and adaptive implementations have separate controlled fixture checks, and the full layered historical B4/B5 experiment is pending.
