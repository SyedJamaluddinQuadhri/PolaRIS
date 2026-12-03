# SIH technical questions

**What decision does the project support?** Given an issue time, vessel and destination, inspect which regional routes satisfy modeled constraints and how uncertain exposure varies between them.

**Why go beyond shortest distance?** Distance alone ignores arrival-time hazards, ice capability and clearance. The planner ranks finite candidate routes on distance, time, fuel proxy, expected exposure and tail loss.

**Why CVaR?** The upper-tail average describes severe modeled outcomes. Each member contributes a complete route loss so exposures along the route retain their dependence.

**Why ensembles and coupling?** Wind and ocean forcing can jointly influence sea ice and iceberg drift. Aligned members preserve that simulated relationship. Permuting entire forcing trajectories provides a comparison with identical marginal fields.

**Did coupling help?** Five of 48 strong-dependence episodes changed route, and the paired confidence interval included zero. General improvement remains unestablished.

**Why gate on evidence?** Unknown and stale inputs cannot establish assessed low hazard. A policy can request updated evidence, at the cost of lower availability and additional waiting.

**When does a vessel replan?** The planner supports updated environmental scenarios. In sequential replay the chosen policy reviews a remaining suffix at a waypoint under the latest available forecast. Holds, switches, time and exposure remain in the ledger.

**What is VOI?** It compares expected downstream decision loss before and after conditioning on possible signals, accounting for cost and delay. A positive modeled estimate can coexist with a worse realized voyage.

**Which datasets and drift models?** The archive uses NOAA/NSIDC SIC and named iceberg positions, with historical wind and depth-specific ocean currents for prescribed-forcing hindcasts. Drift combines wind and currents. Measurement dates, missing hours and release clocks constrain comparisons against stationary and constant-velocity baselines.

**How were results evaluated?** Historical forecast comparisons use chronological partitions and masks. Synthetic navigation comparisons use paired independent worlds; exact small grids provide a routing reference.

**Did forecasting beat persistence?** Strict SIC point forecasts equaled persistence. The frozen CNN had higher retrospective MAE at the tested leads. November SIC intervals undercovered their nominal level.

**Could a ship use this as a safety system?** The evidence supports a regional research demonstration. Operational reliability, calibrated collision probabilities and certified navigation capability have not been established.

**Does it work offline?** Prepare dependencies and build once. All demo forecasts, metrics, voyage records and dashboard assets are then available locally.

**What evidence comes next?** Acquire genuinely timed same-iceberg measurements and their issue-time release history, matched forcing and independent navigation outcomes.
