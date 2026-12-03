# Technical presentation outline

## 1. PolaRIS

Polar Risk & Intelligent Spatial Navigation

Antarctic navigation research demonstrator · SIH26059

## 2. The routing problem

Where can this vessel travel, given the evidence available at departure?

A short path can reach an ice edge after conditions have changed.

## 3. Antarctic operating constraints

Ice concentration, iceberg clearance, speed and travel time interact.

Use the regional Weddell projected grid and the forecast valid at arrival.

## 4. What the observations support

Observation time, public availability and forecast issue time are different clocks.

96 date-spaced pairs had environmental coverage. None qualified for strict joint replay.

## 5. From evidence to a decision

Choose a vessel, inspect the environment, compare feasible routes and review updates.

A route recommendation can be withheld when evidence is insufficient.

## 6. System architecture

Forecast members → vessel hazard → timed graph → route ranking → decision history.

FastAPI serves typed responses to a React dashboard. Archived episodes support offline playback.

## 7. Forecast verification

Strict historical SIC point predictions tied persistence.

November 80% interval coverage reached 54.3%, 51.7% and 47.4% by lead.

## 8. Tail-sensitive routing

CVaR averages losses in the upper tail of complete route-member outcomes.

Exact small grids matched 30 of 32 feasible objectives. Worst relative gap was 17.44%.

## 9. Coupling and evidence

Shared forcing preserves dependence across sea ice and iceberg motion.

Five of 48 strong-regime routes changed. General realized benefit remains unestablished.

## 10. Sequential navigation

A vessel moves from its current position. Released forecasts can trigger review of the remaining route.

Demonstrate the clock, completed track and changed suffix in episode 22.

## 11. Value of information

Score possible signals by how they change an admissible decision, then subtract modeled costs.

Eight S5 acquisitions raised realized loss compared with the no-acquisition system.

## 12. Live application walkthrough

Compare vessels. Apply an evidence update. Replay a request, delivery and completion.

Use the stable and incomplete cases to show when the system skips or stops.

## 13. Integrated result

Each primary policy completed 58 of 60 held-out synthetic voyages.

S5 mean loss 6.851; S0 mean loss 6.029. Paired S0 minus S5 interval −0.980 to −0.670.

## 14. Practical contribution

One inspectable chain connects forecast availability, vessel constraints and downstream consequences.

Open the episode ledger to audit a specific decision and its realized cost.

## 15. Next validation milestone

Obtain clocked iceberg measurements, release metadata, archived forcing and independent route outcomes.

Rehearse the local release on venue hardware. Field navigation certification remains outside the evidence.
