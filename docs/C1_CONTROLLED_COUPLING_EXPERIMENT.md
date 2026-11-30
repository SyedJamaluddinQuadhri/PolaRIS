# C1 controlled coupling experiment

**SYNTHETIC / CONTROLLED SIMULATION**

## Eligibility and design

The Phase 4A calibration selection retained symmetric intervals. The asymmetric candidate narrowed the aggregate intervals but reduced mixed-ice coverage, and the test used retrospective final composites. No horizon has verified operational uncertainty calibration adequate for transferring into this study. The historical environmental ledger still has zero strictly eligible joint episodes. This experiment leaves the December 3 evaluation reservation in place. [Phase 3 verification](HISTORICAL_FORECAST_VERIFICATION.md) · [Phase 4A results](MULTISEASON_SIC_VALIDATION.md) · [Environmental ledger](../data/evaluation/scientific_validation/environmental_matching/counts.json)

The configuration was committed at `31e4eba`. The reference uses the position-correction fixture in the east–west corridor, the research vessel, the 72 h last-arrival limit, and the standard balanced objective with CVaR at 90%. Five forcing regimes each have 48 independent simulation episodes. Every episode draws a 24-member forecast and one verifying realization from separate random streams. Each sensitivity decision reuses the episode's random histories. Scenario clocks label positions within the simulator. [Registration](../configs/c1_controlled.json)

B0 uses the existing deterministic persistence and constant-velocity configuration. B2 links SIC convergence to the same evolving driver used for wind and currents, and winds and currents drive the simulated iceberg. The controlled coefficient maps strong, moderate, weak, near-independent and opposing SIC–forcing relationships. Opposing dependence represents reduced local ice concentration during stronger southward iceberg advection in this stylized region. B1 permutes the intact wind–current–iceberg bundle relative to SIC. This controls dependence with SIC while preserving wind–current–iceberg physics and whole-member spatial and temporal structure. Marginal equality is checked on the complete arrays and forcing-bundle multiset. Finite permutations may leave residual sample correlations.

The route menu was frozen at `a1e250d` before episodic evaluation. It uses cell paths from deterministic and coupled development runs. Each method replays the same geometries, then selects from the feasible intersection under production vessel, evidence, and clearance rules. Schedules under B1 and B2 must match for every jointly feasible geometry. Fixed-path additive mean exposure must also agree. Cases with an empty intersection count as abstentions. The comparison ranks every route on the shared menu with a fixed tie-break. It is exact on that menu. Geometries outside the menu can be better. [Candidate menu](../data/evaluation/scientific_validation/c1_controlled/candidate_menu.json)

Realized loss sums the production edge exposure at the forecast route's scheduled cells and times in the independently drawn truth. Route feasibility in truth is recorded separately. Severity-hours are simulation proxies. The 48 h sensitivity uses the same two-hour forecast schedule and a shorter last-arrival gate. It does not train or issue a separate forecasting model. Spread factors 0.7 and 1.3 alter forecast SIC deviations around the member mean, subject to clipping. The truth stays fixed. These settings are controlled misspecification, with the original uncalibrated spread as the reference. [Statistical evaluation](C1_STATISTICAL_EVALUATION.md)

## Routing checks

The production route search agreed with enumeration on all 36 feasibility entries. It matched 30 of 32 feasible exact objectives and had a 17.44% worst relative gap across the nine small grids. The benchmark reproduced the archived post-optimization values exactly outside timings. Its message comparing against the older Phase 5 baseline reported a mismatch because that baseline predates the waypoint search. Median fixture search was 6.94 ms across fixture medians, and the regional demo median was 0.731 s. For each selected experimental route, the scorer recomputes CVaR independently from its complete vector of member losses using the threshold-plus-excess formula. [Routing benchmark](../data/evaluation/scientific_validation/c1_controlled/routing_benchmark.json)

## Reproduction

Run from the repository root in the PolaRIS Python environment.

```sh
python -m scripts.evaluate_c1_controlled --freeze-menu --output /tmp/polaris-c1-menu
cmp data/evaluation/scientific_validation/c1_controlled/candidate_menu.json /tmp/polaris-c1-menu/candidate_menu.json
python -m scripts.evaluate_c1_controlled --output /tmp/polaris-c1-repeat
cmp data/evaluation/scientific_validation/c1_controlled/results.json /tmp/polaris-c1-repeat/results.json
python -m scripts.benchmark_route_optimization --output /tmp/polaris-c1-exact.json
```

The evaluation reads the checked-in frozen menu. Scientific results and timing measurements are separate. The episode records include the seed coordinates, permutation, candidate IDs, timed paths, forecast and realized risk, distances, ETA and truth violations.
