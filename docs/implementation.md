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

## Historical validation extension

- Retrieved 76 days of public ERA5 and GLORYS12V1 fields and created a separate prescribed-forcing cube. Forecast comparisons used 95 original scatterometer observations to assemble 11, 7, and 5 paired held-out endpoints at 24, 48, and 72 h. Current alone had endpoint errors of 5.13, 6.51, and 3.75 km. Adding fixed 2% windage raised the errors to 12.31, 21.90, and 32.91 km. Only two named icebergs contributed paired held-out cases, and interval fitting used two to three cases per lead.
- The 79-file G10016 near-real-time SIC replay uses the latest file whose conservative metadata timestamp meets the cutoff. Thirteen held-out issues have input ages of 6–11 days. SIC persistence MAE was 6.61, 7.70, and 9.51 percentage points at 24, 72, and 168 h.
- The historical sea-ice route replay abstained across all 13 issues in both originally fixed corridors. A supplementary control selected solely from training vintages yielded 13 paired paths. Both objectives produced zero observed SIC exposure in that control. The control confirms the archive-to-route workflow and gives no evidence of an exposure improvement.
- Corrected BYU archive size metadata to nautical miles based on the provider's bundled documentation. The size fields are unused by the benchmark models.

- Verification ran 28 Python tests, static checks, and both desktop and mobile browser workflows.
- A public archive audit found 39 of 39 eligible NOAA GFS forecast objects and 36 of 39 NOAA RTOFS candidate objects for the 13 held-out issues at 24–72 h. Eleven official USNIC report vintages covered two in-region named icebergs and yielded zero exact pairs at those horizons. The forecast audit checked object metadata. Regional forecast payload values were outside the audit's scope.

## Release audit

- A clean extraction matched the source bundle to the repository, installed the Python and JavaScript dependencies, and ran the application. The archived sea-ice, prescribed drift, issue-time, route replay, and CPU CNN reports reproduced. The synthetic decision reports were regenerated after the routing corrections.
- Multi-bin routes now check iceberg clearance along each forecast interval. Held-out feasibility checks use the published route times. Regression tests cover the midpoint crossing and replay retiming cases.
- The API reference uses bundled Swagger assets. The source download control is visible at mobile widths. Vite and esbuild were updated to patched versions.
- The updated ZIP passed 30 Python tests, four browser workflows, and the type and lint checks. The audit exercised 72 forecast combinations, 24 route configurations, and five malformed or infeasible requests. A live ERA5/GLORYS retrieval matched the archived grid values and the NOAA/USNIC availability counts reproduced. The existing Docker image ran the audited application with networking disabled. A fresh image build reached the workspace storage limit.

## Remaining validation

Joint issue-time replay still needs matched iceberg observations with defensible availability timestamps and regional decoding of the audited GFS/RTOFS payloads. The current paired scatterometer sample is too small for a defensible historical joint uncertainty calibration. Real-world H1–H5 claims require held-out navigation-decision evaluations beyond this pilot. The exploratory VOI and adaptive implementations retain separate fixture checks.

## Phase 8 integrated data flow

Archived NOAA/NSIDC grids and iceberg/forcing records → source manifests, masks, availability checks → historical forecast and eligibility reports. These outputs remain separate from the synthetic branch.

Seeded shared forcing → SIC and iceberg member trajectories with wind/current bundles → dated releases → vessel-specific field and evidence masks → timed feasible route candidates → whole-member route CVaR ranking → committed suffix. The waypoint engine executes only the next leg and carries its end cell and UTC clock forward. Periodic review or an eligible acquisition may change the remaining suffix. A simulated product is checked on delivery; the evaluator separately replays the executed edge against the verifying world. Route, release, acquisition and realized-loss logs feed the offline digest-checked FastAPI replay. Distances are in projected EPSG:3031 meters at the field boundary, kilometers in the voyage log, and hours in the simulator. SIC is a fraction. The field receives ocean and wind vectors in m/s.

[Integrated architecture and evaluation](PHASE8_END_TO_END_VALIDATION.md)
