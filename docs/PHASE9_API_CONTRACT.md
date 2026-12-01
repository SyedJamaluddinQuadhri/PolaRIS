# Dashboard API contract

FastAPI generates the versioned request schemas at /openapi.json and serves interactive docs at /docs. The dashboard uses the same origin by default. All requests use finite grid indices within the frozen region, timezone-aware departure timestamps, and two-hour forecast leads.

| Workflow | Contract |
|---|---|
| Health | GET /health returns service mode and optional source-bundle availability. |
| Environment and profiles | GET /environment takes case, method, vessel and hour. It returns metadata, projected x/y axes in meters, vessel specs and per-cell values and quality. SIC and event frequency are fractions. Nullable fields represent unavailable information. |
| Iceberg track | GET /icebergs takes case, method and hour and returns projected member trajectory and selected position data. |
| Forecast and evidence | POST /forecast/sea-ice and POST /forecast/iceberg return source and validity metadata. GET /quality and POST /hazard/build return quality and hazard diagnostics for a cell. |
| Plan and retrieve | POST /route/optimize takes vessel, method, start, goal and departure_time. GET /route/{route_id} retrieves an in-process route. Each result includes UTC clocks, projected points, km, hours and severity-hour exposure. |
| Replay a pre-departure update | POST /route/replan takes route_id and updated case. It returns trigger, status, updated route and counterfactual diagnostics. |
| Pre-departure observations | POST /observations/value accepts route inputs for probabilistic scenarios and returns feasibility, gross and net VOI, modeled price and recommendations. Candidate lead is a forecast clock. The endpoint omits acquisition delay. |
| Voyage playback | GET /validation/integrated/{episode}/{system} returns a digest-checked Phase 8 record with seed, family and sequential events. S0 through S5 are accepted. Replay positions are local to the study crop. The client advances through the returned event sequence. |
| Research | GET /model/{model_id} serves archived report metrics and provenance. |

Input errors return 422. Conflicting scenario or unsupported route calculations may return 409. Missing route IDs and unknown replay episodes return 404. Unavailable replay artifacts return 503. The client discards obsolete requests, sets a 20-second response deadline and distinguishes network failure from a backend validation message. The deadline applies to the client only.
