# System architecture

The React/TypeScript dashboard uses a central same-origin JSON client. FastAPI serves the Vite build, validates request inputs and delegates to the scientific package. The regional canvas draws EPSG:3031 meter coordinates. It consumes projected coordinates directly, avoiding geographic longitude interpolation across the dateline. Global mapping is outside the supported extent.

Archived NOAA/NSIDC SIC, iceberg fixes and forcing → availability and QA ledgers → historical evaluation. The simulation branch uses seeded SIC and forcing members → vessel hazard fields → evidence gate → time-expanded search → whole-route expected loss and CVaR → route ID and UTC schedule. Updates reuse that schedule. At sea the sequential simulator advances committed legs, releases observations at their simulated times and records waits, exposure and termination. The browser replays these saved steps.

[Module and data flow](implementation.md) · [Interfaces](FINAL_API_DOCUMENTATION.md)
