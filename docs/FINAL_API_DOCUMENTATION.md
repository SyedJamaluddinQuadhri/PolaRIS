# Final API reference

The running server publishes machine-readable schemas at /openapi.json and Swagger UI at /docs. Start with GET /health, GET /environment and GET /icebergs. POST /route/optimize with an empty JSON object obtains the default alternatives. Use the balanced route_id with POST /route/replan and case "withheld". POST /observations/value with probabilistic route inputs scores hypothetical measurements. GET /validation/integrated/22/S5 returns matching voyage steps, provenance and realized outcomes.

Route IDs belong to the current backend process. For reproducible navigation playback, retain episode and system identifiers. Inspect error codes before using payload values. [Schema fields, units and response errors](PHASE9_API_CONTRACT.md)
