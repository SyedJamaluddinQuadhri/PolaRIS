# PolaRIS requirements and decisions

PolaRIS is a regional Antarctic navigation research prototype for SIH26059. The Research Novelty Blueprint (A) defines C1 coupled forecast dependence and C2 evidence-aware decisions as hypotheses to test. C3 observation acquisition is exploratory. The Technical Implementation Plan (B) defines the contracts, dependency order, and demonstration gates. Persistence, physics drift, CVaR, replanning, and counterfactual replay have prior art. H1–H5 require supporting experiments before any comparative scientific claim.

| Requirement | Inputs → outputs and dependency | Acceptance gate |
|---|---|---|
| B D1, §3–5 / A §5.1 | NSIDC SIC/QC, USNIC positions, wind/current → projected cube, masks, tracks, manifests and chronological replay | Check source digest, CRS, valid range, QA flags, time ordering and publication cutoff. |
| B D2, §6 | Issue-time snapshot → SIC persistence and iceberg constant/physics drift | Held-out MAE/RMSE, ADE/FDE at specified horizons and known-vector integration checks. |
| B D3 / A §4.1, §4.5, H1 | Forecasts and fitting blocks → scenario members, calibration and dependence diagnostics | Preserve IDs and time blocks, verify matched marginals, evaluate 80%/95% coverage, energy score and held-out paired route loss. |
| A §4.2, H2 / B §7 | Freshness, coverage, flags, horizons, disagreement → categorical evidence and reason codes | Withheld SIC, long track gaps, missing sources and stale evidence produce distinct warnings or abstention. |
| B D4 / A §4.3 | Scenarios and vessel → event frequency, severity vector, hard constraints and separate quality state | Use arrival-time conditions, preserve scenario alignment and expose unknown cells. |
| B D5 / A §4.3 | Hazard field, endpoints and weights → graph candidates, timed paths, route-level CVaR, four objective choices | Compare against Dijkstra/static A*, exclude hard constraints, verify fractional empirical CVaR and shared scenario loss vectors. |
| B D6 / A §4.5, H4–H5 | Previous path and updated snapshot → trigger, retention/switch and controlled attribution | Verify critical, harmless and switching cases. Compare with always-replan and threshold-only policies. |
| A §4.4, H3 / B §9 | Scenario-conditioned observations → experimental net VOI | Compare no request, random, max uncertainty and decision-aware acquisition on independent outcomes. |
| B D7 / A §5.2 | Frozen replay and vessel assumptions → B0–B5 ablations | Keep B1/B2 path risk identical for the H1 comparison. Hold realized truth and test blocks constant. |
| B D8, §10, §14–17 | Typed API, local assets and cached case → dashboard and offline demo | Validate endpoints, map and timeline, route alternatives, update trace, and a run with external traffic blocked. |

## Stage 0 decisions

- Historical pilot: northern Weddell Sea and eastern Antarctic Peninsula, EPSG:3031, 25 km cells, x from −2,575,000 to −1,500,000 m and y from 950,000 to 1,725,000 m. The interval August–mid-October 2023 covers an active A23A track and changing winter SIC. This is one pilot window.
- Demo: separately labeled synthetic Weddell Sea corridor at 25 km spacing. Shoreline, observations, restriction mask, event update, and losses are synthetic. The same API uses the real archived data only to display separately labeled baseline results.
- Use SIC leads 24/72/168 h and iceberg leads 24/48/72 h for historical metrics. The demonstration hazard grid is sampled every 2 h through 72 h. Chronological splits include a target embargo at each split end.
- Source availability is distinct from observation time. Realistic replay requires verified availability timestamps and excludes future observations and reanalysis. A prescribed-forcing hindcast admits future forcing explicitly. Reprocessed 2023 CDR and retrospectively aggregated iceberg records only support an archival observation-date benchmark with the available metadata.
- The offline forecast uses local current plus an illustrative 2% wind drift coefficient. The fixture fits block residuals and empirical intervals on its validation partition. It cannot establish operational calibration.
- Vessel tiers, threshold values, restricted cells, and objective weights are illustrative. Use a 90% tail level fixed before evaluation. Path exposure is a severity-hour index and relative fuel uses weighted projected distance. Scenario event frequencies describe a stated threshold event.
- An uncalibrated forecast remains low confidence. Missing critical evidence suppresses public event-frequency and route-risk estimates for affected locations or routes. B3 excludes insufficient-evidence paths. In the isolated B2 ablation the original forecast fields remain fixed while the quality tags are withheld.
- The blueprint labels B5 as building on B4, while the engineering plan places adaptation ahead of optional VOI. The software can exercise and test adaptation with B3. Full B5 requires B4 and the historical experiment.
- The route search uses scalar A* candidate generation followed by exact empirical CVaR over complete paths. It is an approximation to global risk-sensitive optimization. Each route uses common reference timing across its scenarios.
- Use EPSG:3031 canvas rendering for the offline map. Projected cells and clipped route geometry share the backend coordinate system. The MapLibre stack would require reprojection or an extra projection layer for this grid. FastAPI serves the single frozen dataset locally and uses a bounded session cache in place of PostGIS for the offline MVP.

## Development order

Freeze assumptions → retrieve/QC data → run historical baselines → certify the fixture's data-to-route path → build ensemble, quality and whole-route risk → integrate updates and the UI → review experimental gates.


## Historical validation extension

The 2023 prescribed-forcing cube uses public ERA5 10 m winds and GLORYS12V1 surface currents. The forecast benchmark uses direct BYU scatterometer fixes, keeps the original USNIC-only results, and scores identical test cases across four drift models. A separate 2026 NOAA/NSIDC near-real-time pilot enforces file vintage cutoffs for SIC persistence and feeds a research-only SIC route replay. The joint historical scenario and route-validation gate still requires contemporaneous inputs and denser held-out observations.
