# Dynamic replanning validation

**SYNTHETIC / CONTROLLED SIMULATION**

Phase 5 checkpoint `402a450` retained the production evidence thresholds, with 151 fewer unsupported selections and 151 fewer routes. The 169 jointly accepted schedules tied in realized loss. Phase 4B did not establish a realized coupling benefit. Joint historical eligibility remains zero and SIC uncertainty has no established operational calibration. December 3 is reserved. [C2 results](C2_EVIDENCE_AWARE_VALIDATION.md) · [C1 statistics](C1_STATISTICAL_EVALUATION.md) · [SIC calibration](MULTISEASON_SIC_VALIDATION.md)

Registration `abe6788` fixed 23 benign, environmental, evidence, and disruption strata, with two independent development and eight independent held-out episodes per stratum. The development lock `426c733` retained the production 0.035 score margin. The loss includes executed exposure and waiting exposure, 0.08 per waiting hour, 0.15 per switch, 2 per traversed truth-infeasible edge, and 5 plus 0.015 per remaining km for incomplete voyages. The operational penalties are synthetic units commensurate with severity-hours.

All five policies use the same research vessel, cropped Weddell grid, initial evidence-eligible route, release schedule, truth, balanced objective and CVaR₉₀. R0 retains its committed geometry. R1 reviews at an eight-hour waypoint schedule or when the suffix fails. R2 uses the existing hazard deltas and suffix feasibility. R3 adds strict evidence and changes in warnings or source advisory. R4 adds the selected margin and four-hour cooldown with an infeasible-suffix override. Each triggered policy can use one search through the production candidate generator from its current state. Searches at an identical state and forecast are safely cached.

Waypoint movement commits one neighboring leg at a time and retains already traversed legs. A shared local bridge sensor reveals current-bin vessel/next-cell clearance and current-cell SIC for speed. Forecast checks use the forecast's own issue-relative clock. Along-leg truth is evaluated after commitment. Whole-route CVaR was independently checked for all generated candidates. A held-out forecast change can update SIC using only the observation at its issue time. Arrays generated from separate seeded histories provide physical truth and forecast residuals. Prescribed future trends are shared scenario assumptions and reduce surprise in some strata. Such controls do not provide learned forecast skill.

The shifted-origin small-grid reference enumerated 2,330 physical walks and 548 strict walks. The physical shortcut search missed one of four optimum objectives, with a 0.4773% balanced gap. Strict search matched all four objectives to floating-point tolerance. The nine-grid archived benchmark retains its 17.44% worst gap and Phase 5's evidence-mask fixture retains its 20.48% gap. The isolated small-grid continuation check cannot measure exact optimality for regional voyages or attribute individual voyage outcomes to approximation. [Trajectory and benchmark JSON](../data/evaluation/scientific_validation/sequential/results.json)

Reproduce from the repository root with the project Python environment.

```sh
python -m scripts.evaluate_sequential development --output /tmp/phase6-replay
python -m scripts.evaluate_sequential heldout --output /tmp/phase6-replay
cmp /tmp/phase6-replay/development.json data/evaluation/scientific_validation/sequential/development.json
cmp /tmp/phase6-replay/results.json data/evaluation/scientific_validation/sequential/results.json
python -m scripts.benchmark_route_optimization --output /tmp/phase6-routing.json
pytest -q tests/test_sequential.py tests/test_api.py tests/test_evidence_routing.py tests/test_engine_regressions.py
pytest -q
ruff check .
mypy --explicit-package-bases --ignore-missing-imports polaris scripts/evaluate_sequential.py
```
