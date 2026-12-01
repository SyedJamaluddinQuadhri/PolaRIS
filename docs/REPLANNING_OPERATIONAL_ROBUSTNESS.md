# Replanning operational robustness

**SYNTHETIC / CONTROLLED SIMULATION**

The legacy POST `/route/replan` continues to reevaluate pre-departure routes. The backward-compatible GET `/validation/sequential/{episode_id}/{policy}` exposes recorded validation voyages. It includes current and next waypoint, timestamps, active geometry, forecast issue and release, candidate geometries, predicted risk, evidence advisory, action and realized outcome. Unknown episodes return 404 and unavailable replay data return 503. No live vessel instructions are issued by this endpoint.

Forecast cycles are immutable per episode. Late cycles cannot be selected before their release timestamps. A missing cycle leaves the previous available forecast in service where its numerical support permits. Explicit outage yields a hold. The immediate guard combines measured local conditions with the available forecast and rejects unsupported next-leg occupancy. It cannot foresee conditions along an unexecuted segment. Outages, stale or missing evidence, physical guard holds and timeout events have separate ledger reasons. Conflicting-source advisories trigger review but do not introduce a new exclusion gate.

The operational deadline is a proxy measured in simulation hours. The injected four-hour computation disruption exceeds a two-hour budget and produces eight timeout holds under R1. R4 never attempted a search during the timeout window. This tests timeout disposition. It does not interrupt a live optimizer, simulate sensor loss during a solve, or validate wall-clock deadlines. The archived timing run measured 545 distinct candidate searches with median 18.1 ms, p95 145.1 ms and maximum 369.9 ms on this host.

Phase 7 can test value of information in simulation by randomizing earlier or delayed proof of observation quality during the 24 evidence-wait voyages. Freeze acquisition and delay costs, compare against the same no-query and periodic policies, and use independent verifying trajectories. Historical joint validation still requires timestamped joint forecasts, release lineage, and observed vessel outcomes. [Reproduction](DYNAMIC_REPLANNING_VALIDATION.md)

## Startup and timeout regression coverage · 1 December 2026

The simulator now holds at the starting waypoint if the first forecast has yet to arrive. The initial strict search runs when an eligible forecast becomes available, and the vessel clock includes the hold. An optimizer-raised `TimeoutError` also returns `replanning_timed_out` without committing movement. This handling covers both the initial search and mid-voyage replanning. It requires the search to signal a timeout and does not enforce a wall-clock deadline. The search cache keys the destination as well as the current waypoint, departure clock and forecast graph.
