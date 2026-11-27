# Routing correctness

## Route optimization follow-up · 24 November 2026

On the six archived synthetic fixtures, exact matches rose from **15/20 to 18/20 feasible objectives**. The worst relative objective gap fell from **45.91% to 17.44%**. Both versions matched all 12 feasible objectives on three additional fixtures. The regional demo took about 0.10 seconds longer in the median timed run.

### Search diagnosis and change

Time-expanded A* keeps a scalar best cost per (row, column, arrival bin). That is sufficient for each additive search it runs. The initial searches use distance, time, fuel and mean exposure. Further balanced searches use a stressed member, lateral biases and mean exposure. Two paths to the same timed cell can have different loss vectors even when their scalar costs agree. A subsequent leg can change which members fall in the upper tail. Ranking the generated routes by whole-route CVaR therefore cannot recover every optimum. In the original five misses, the exact path was absent from the pool. Independent rescoring agreed with production to within 2.8 × 10⁻¹⁷ on the archived cases.

The optimizer now takes the best original candidate for each objective with a positive CVaR weight and visits its interior waypoints once, in departure order. At each waypoint it considers the common neighbors of the preceding and following cells. Each substitution replays the full route from its original departure, including the vessel-specific durations, diagonal and iceberg clearance checks, evidence policy, and per-member losses. It retains the best feasible substitution improving the full objective by more than 10⁻¹² at that waypoint. All original candidates remain eligible. Fast and fuel already have additive objectives. The public interfaces, static routing branch, risk weights and two-hour motion model are unchanged.

### Measured outcomes

| Measure | Phase 7 optimizer | With waypoint search |
|---|---:|---:|
| Archived exact objective matches | 15/20 | 18/20 |
| Archived mean / worst relative gap | 3.87% / 45.91% | 1.00% / 17.44% |
| Added exact objective matches | 12/12 | 12/12 |
| All feasibility decisions agreeing with enumeration | 36/36 | 36/36 |
| Mean selected CVaR₉₀ over 20 archived feasible objective entries, severity-hours | 2.571 | 2.363 |
| Archived optimization time, median of six fixture medians | 10.27 ms | 12.87 ms |
| Regional Weddell demo optimization time, median | 0.764 s | 0.863 s |

Each row below covers a former miss. Objective gaps are relative to the minimum normalized objective. CVaR₉₀ measures the forecast upper tail of complete route exposure, in severity-hours. The exact column reports CVaR on the objective-minimizing path.

| Fixture and objective | Gap before → after | CVaR₉₀ before → after | Exact path CVaR₉₀ |
|---|---:|---:|---:|
| Local missing data and land, safer | 1.24% → 0% | 1.641 → 1.482 | 1.482 |
| Persistent anomalies, research vessel, safer | 18.18% → 0% | 3.296 → 2.423 | 2.423 |
| Persistent anomalies, research vessel, balanced | 4.40% → 0% | 3.296 → 2.423 | 2.423 |
| Persistent anomalies, ice-capable vessel, safer | 45.91% → 17.44% | 3.397 → 2.271 | 1.706 |
| Persistent anomalies, ice-capable vessel, balanced | 7.67% → 2.56% | 3.397 → 2.271 | 1.706 |

All 15 previously matched objectives stayed matched. Both versions abstained on every objective for the disconnected grid. The added fixtures exercised a 16-member persistent field (1,435 feasible first-arrival walks), a 24-member moving ice front with multi-bin legs (7 walks), and a 16-member masked field (79 walks). At the 90% tail level those ensemble sizes include a fractional member weight. All objective comparisons used the same edges, synthetic forecasts and exhaustive reference before and after. Matches use an absolute objective tolerance of 10⁻¹².

The two remaining misses share one timed path. Its safer score is 0.145658 against the exact 0.124028. Its three feasible one-waypoint alternatives all score worse, with the best at 0.162172. The corresponding balanced values are 0.186799 for the selected path and 0.193595 for its best one-waypoint alternative. Reaching the exact path requires changing two intermediate cells together. A single sweep also preserves the seed's waypoint count. There is no general gap bound. All measurements here concern synthetic routes under the discrete motion model. The regional timing has no exact reference or independent navigation outcome.

### Reproduction and files

The benchmark calls the public optimizer on a prebuilt hazard field, with a fresh graph and edge cache each time. It records five wall-clock measurements per fixture and five for the default 24-member coupled Weddell case, research vessel, departure four hours after issue. Timings omit field construction and exhaustive enumeration. Host load affects the measured latency.

Commands run from the project root with the repository Python environment:

```sh
python -m scripts.benchmark_route_optimization --output data/evaluation/route_optimization/before.json
# After the routing change
python -m scripts.benchmark_route_optimization --output data/evaluation/route_optimization/after.json
python -m scripts.benchmark_route_optimization --output /tmp/polaris-waypoint-repeat.json
```

To reproduce the first command separately, use a fresh extraction of the Phase 7 bundle and copy the current benchmark script, fixture config and routing validation module into it. Use its bundled `polaris/routing.py` (SHA-256 `94e72ad26178a2fa58cba55e57305e943b7bcc80871244c19733e057729b7702`). Each JSON records the tested routing source hash, fixture definitions, timed paths, exact and approximate scores, CVaR and raw timing samples. The original six baseline case records matched the frozen Phase 5 entries exactly. [Baseline JSON](../data/evaluation/route_optimization/before.json) · [Revised JSON](../data/evaluation/route_optimization/after.json) · [Verification commands and results](CODEX_IMPLEMENTATION_STATUS.md)

## Phase 5 reference measurements

The following sections record the original Phase 5 implementation and results.

## Arrival timing and route-level tail risk

The routing graph uses two-hour forecast bins and estimates arrival time using the vessel speed and SIC. A fixed timed route checks occupancy across each leg, including its endpoints and diagonal corner constraints. Trapezoidal exposure preserves the member index at every sample. The route accumulates the complete vector of member losses before calculating the empirical upper tail.

An eight-member analytic fixture uses two four-hour legs, different stressed members on each leg, and an independently specified loss at the final arrival. Every computed member loss matched its analytic value exactly. Route CVaR at 90% was 1.351098 severity-hours. The sum of the two leg CVaRs was 2.289360. At 70%, the tail covers 2.4 member weights, and CVaR was 1.282292 by both the production and independent threshold-plus-excess calculations.

A separate regression moved the issue forward two hours while keeping the departure and physical valid times fixed. The endpoint shifted from lead eight to lead six, and ETA and exposure stayed the same. Another test introduced a missing destination forecast only at arrival. Both routing policies rejected the leg even though valid zero SIC was available at the initial lead.

## Exact small-grid references

The enumerator visits every legal timed walk through its first arrival, including cycles, within the configured horizon. It shares the production feasibility and edge-loss model. It ranks paths with an independently calculated empirical CVaR using the threshold-plus-excess formula. Reported relative gaps are the difference between the candidate and exact normalized objective divided by the exact objective. Ties within numerical tolerance are recorded as zero gaps.

| Synthetic fixture | Feasible terminal walks | Objectives with positive gap | Largest relative gap |
|---|---:|---:|---:|
| Archived reference | 137 | 0/4 | 0.00% |
| Moving ice front | 2,130 | 0/4 | 0.00% |
| Localized missing data and land | 440 | 1/4 | 1.24% |
| Persistent member anomalies, research vessel | 1,219 | 2/4 | 18.18% |
| Persistent member anomalies, ice-capable vessel | 1,219 | 2/4 | 45.91% |
| Numerically disconnected | 0 | Both searches abstained | — |

All 24 fixture/objective entries agreed on feasibility. The approximate optimizer matched the exact objective in 15 of the 20 feasible comparisons. The fast and fuel objectives matched in all five feasible fixtures. The largest gap occurred in the safer objective for the ice-capable vessel with persistent member anomalies. The objective was 0.180964 against the exact 0.124028, an absolute gap of 0.056936. The selected path had a forecast CVaR of 3.397177 versus 1.706165 on the exact path. All five positive-gap exact paths were absent from the candidate set. Production and independent scores for the selected paths agreed to 2.8 × 10⁻¹⁷ or better.

Candidate generation uses scalar searches, a stress member and lateral exploration. The ranking then applies route-level CVaR to those candidates. Persistent losses concentrated in particular members can make a path preferable under the full risk objective while it falls outside the generated candidate set. These observed gaps quantify the search approximation on these fixtures. The reference shares the discrete motion and constraints of the production graph. It lacks waiting edges and provides no bound for arbitrary regions or continuous vessel motion.

## Constraints and replanning

The regressions exercise SIC reaching a vessel's capability threshold, vessel-specific iceberg clearance between endpoints, numerical gaps at arrival, age cutoffs, and forecast updates. The pre-departure hysteresis control uses a reopened shortcut with a normalized objective gain of 0.005716. A new evidence warning triggers reevaluation. At the configured margin of 0.035, hysteresis keeps the viable detour. Threshold-only replanning switches to the shortcut. Both preserve the absolute departure and rebuild their lead times for the new issue. The evidence ablation separately exercises switching when the existing route becomes ineligible and abstention when no eligible route remains.

## Reproduction

```sh
python -m scripts.evaluate_evidence_routing
python -m scripts.evaluate_evidence_routing --output /tmp/polaris-phase5-repeat
cmp data/evaluation/phase5/routing_validation.json /tmp/polaris-phase5-repeat/routing_validation.json
pytest -q tests/test_evidence_routing.py tests/test_engine_regressions.py tests/test_science.py tests/test_api.py
```

The routing output includes each exact and approximate timed path, scores, analytic fixture member losses, and the replanning trace. [Versioned configuration](../configs/evidence_routing.json) · [Routing JSON](../data/evaluation/phase5/routing_validation.json)
