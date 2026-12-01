# Phase 9 full-stack integration

Started on clean main at aab668f. Reviewed the Phase 8 readiness, claims, robustness, reproducibility and integrated results. The React 19 and TypeScript application already used FastAPI for the regional projected map, route planner, updates and research reports. The Phase 6–8 archived replay APIs and the pre-departure observation-value API lacked corresponding dashboard workflows.

The integration priorities were to expose those real endpoints first, verify provenance and temporal state in the browser, then strengthen local packaging. The three dashboard views share one application shell. Navigation uses the production synthetic planner. Voyage replay reads six policy results for the same episode from the Phase 8 ledger. Research presents archived forecasts, retrospective hindcasts and simulations in their existing categories.

Replay state lives in the browser and advances only to a recorded decision waypoint or the recorded terminal state. A seek or policy change does not mutate server data. Reset clears playback and observation inspection. Data from obsolete requests are discarded. Delivery outcomes appear after the recorded decision time. The same-world comparison table shows the completed experimental outcomes separately from the active playback clock.

The planner uses real vessel inputs and preserves absolute UTC departure on a forecast update. Route IDs reference the API's existing bounded, process-local registry. Observation evaluation scores the selected pre-departure inputs. It does not schedule an observation. Sequential acquisitions are read-only records from the synthetic experiment.

Phase 8 scientific artifacts and checksums remain authoritative. Model, hazard, routing, evidence and measurement algorithms were reused. See the [API contract](PHASE9_API_CONTRACT.md) and [release verification](PHASE9_RELEASE_READINESS.md).
