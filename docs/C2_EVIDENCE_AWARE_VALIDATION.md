# C2 evidence-aware routing validation

**SYNTHETIC / CONTROLLED SIMULATION**

Registration `6304d85` fixed 21 regimes, independent development and evaluation seeds, a shared Phase 4B route menu, the research vessel, CVaR₉₀, and the production balanced objective. The study used 168 development episodes and 336 held-out episodes. Each episode draws 24 forecast members, a separate verifying realization, and a separate metadata random stream. No route or cell is a statistical replicate. B2 scores the entire forecast-feasible menu. B3 screens that same menu with the production evidence gate. B4 is the explicit decision status and update request associated with B3.

The audit criterion is fixed before routing and checked against each candidate's timed occupied and diagonal clearance cells. A supported route requires direct unflagged SIC, valid observation and release clocks, SIC no older than 120 h, iceberg evidence no older than 96 h, forcing lineage, and no strong unresolved source conflict. Moderate conflict is a review condition. This criterion models a documentation standard. The simulations do not establish that each flagged route would be dangerous. [Registration](../configs/c2_controlled.json)

The development selection at `7786b77` retained B3. The development loss counted unsupported selections plus abstentions where another audit-supported route existed. B3, tighter gates (96 h SIC/72 h iceberg), and looser gates (144 h/120 h) scored 32, 40, and 44 respectively across 168 episodes. Alternatives are descriptive and use the same missingness rules. The thresholds were never fitted on evaluation truth.

| Held-out policy | Available | Abstained | Unsupported per attempt | Unsupported among selections |
|---|---:|---:|---:|---:|
| B2 | 320/336 (95.2%) | 16/336 (4.8%) | 215/336 (64.0%) | 215/320 (67.2%) |
| B3 and its B4 disposition | 169/336 (50.3%) | 167/336 (49.7%) | 64/336 (19.0%) | 64/169 (37.9%) |
| Tighter | 153/336 (45.5%) | 183/336 (54.5%) | 64/336 (19.0%) | 64/153 (41.8%) |
| Looser | 192/336 (57.1%) | 144/336 (42.9%) | 87/336 (25.9%) | 87/192 (45.3%) |

The 64 residual B3 unsupported selections came equally from partial SIC metadata, missing forcing lineage, strong conflict and contradictory source indications. The tighter setting additionally rejected 16 audit-supported cases. The looser setting accepted 23 additional unsupported cases. High-hazard fresh and high-hazard missing-SIC conditions received 16 and zero B3 routes, respectively. All 151 B2-only routes were feasible when replayed against the independent simulated truth, including 135 episodes without the imposed high-hazard SIC uplift. The fixed audit still classified them as unsupported. Feasible hindsight alone cannot establish that abstention was unwarranted.

Each degradation prescribes metadata or mask changes. Numeric wind removal, unlike loss of forcing metadata, also removes forecast support and blocks both methods. Flagged or derived observations are masked rather than interpreted as low SIC or independent observations. Conflict categories are synthetic lineage annotations. They do not reconstruct provider disagreement or blend the conflicting values into a second forecast. The localized gap did not change a selected route on this menu. The older monitored replanning experiment supplies a distinct positive mechanism example.

## Exact search

Reproduced the existing nine-grid benchmark and added a one-cell evidence gap to the known ice-capable persistent-member fixture. B2 and B3 both agreed with enumeration for all four feasibility decisions in the new test. The evidence mask reduced legal first-arrival walks from 1,219 to 188. Worst production candidate-search gap increased from 17.44% to 20.48%, and the balanced objective gap increased from 2.56% to 4.12%. The safer and balanced exact schedules were absent from both generated pools. Independent score checks agreed, locating the gap in candidate generation. The main paired experiment uses the same frozen menu, so it does not confound the policies with separate searches. Its results cannot bound regional optimum error.

[Held-out results and exact routes](../data/evaluation/scientific_validation/c2_controlled/results.json) · [Development fits](../data/evaluation/scientific_validation/c2_controlled/development.json) · [Risk–coverage evaluation](C2_RISK_COVERAGE_EVALUATION.md)

## Reproduction

Run the following from the repository root in the PolaRIS Python environment.

```sh
python -m scripts.evaluate_c2_controlled development --output /tmp/c2-replay
python -m scripts.evaluate_c2_controlled evaluation --output /tmp/c2-replay
cmp /tmp/c2-replay/development.json data/evaluation/scientific_validation/c2_controlled/development.json
cmp /tmp/c2-replay/results.json data/evaluation/scientific_validation/c2_controlled/results.json
python -m scripts.evaluate_evidence_routing --output /tmp/polaris-c2-legacy
python -m scripts.benchmark_route_optimization --output /tmp/c2-route-benchmark.json
pytest -q tests/test_c2_controlled.py tests/test_evidence_routing.py tests/test_engine_regressions.py tests/test_science.py
pytest -q
ruff check .
mypy --explicit-package-bases --ignore-missing-imports polaris scripts/evaluate_c2_controlled.py
```

Both C2 artifacts reproduced byte-for-byte. The focused suite passed 60 tests. The full suite passed 169 tests with five existing Starlette and pyproj deprecation warnings and no skips. Ruff passed and mypy reported no issues across 29 files. The benchmark's printed comparison with the older pre-refinement Phase 5 archive returned false. Scientific fixture results matched the later Phase 4B benchmark across all nine grids when wall-clock timings were omitted.
