# Phase 6 decision-aware value of information (C3)

**Status: exploratory.** The original PolaRIS Weddell fixture still shows zero navigation regret reduction. The positive results below come from controlled synthetic routes with simulated SIC readings.

## Why the original corridor had zero regret

The original evaluator exposed the distinct winners of four route objectives to VOI, giving three timed candidates. VOI selected the candidate with the smallest forecast mean severity exposure. That choice had the smallest realized exposure in all 24 reserved environments. The other two paths exceeded it by at least 12.058 and 0.494 severity-hours. The expanded generated set included a fourth path, whose realized excess ranged from 0.0054 to 0.1039 severity-hours. The baseline remained the minimum in every episode. Checking the realized constraint flags separately did not change the oracle loss. One unselected route violated a modeled constraint in eight episodes.

Both route pools gave the same preferred action below and above the prior median for each catalog entry. Gross VOI was zero for all three readings. Simulated forecast spreads at the two-hour observation opportunity were 220 m for iceberg northing and 0.0091 and 0.0054 for central and southern SIC. At reference costs, no observation and decision-aware VOI each had zero regret and zero spending. Random and maximum-uncertainty each bought 24 readings, changed no routes and spent 2.20 and 2.40 severity-hours equivalent, respectively.

The VOI endpoint now uses all generated, assessed timed candidates from the existing search. It filters measurement support and marks a reading infeasible for the decision if its lead exceeds the time available or its SIC observation is withheld or invalid. The catalog contains three fixed synthetic opportunities. No live acquisition is initiated.

## What is valued and how it was evaluated

Each candidate measurement has two possible outcomes, split at the median of its simulated forecast readings. For each outcome, the evaluator uses the forecast members consistent with that reading and minimizes their mean route exposure. The sum of the two conditional minima weighted by their empirical outcome probabilities is the expected exposure after observation. Gross benefit is the reduction relative to the prior minimum. Net value subtracts the one-reading cost. Decision-aware acquisition buys only the best eligible reading with strictly positive net value, allowing for numerical roundoff. Random draws uniformly from the eligible catalog and maximum-uncertainty uses forecast standard deviation divided by the reference scale. Both benchmark policies use their one-reading budget whenever a candidate is available.

Held-out readings go through the already fitted threshold and conditional route choices. Each policy is evaluated on the same realized environments. Regret is the selected timed route’s realized exposure minus the lowest realized exposure in the fixed candidate set for that episode. The evaluator records physical constraint flags separately. The decision objective is expected severity-hours. Timed routes are chosen from a fixed candidate set and kept fixed after the reading, so the study covers neither a fresh route search nor a CVaR objective after observation. Acquisition costs are expressed in severity-hours equivalent and have no operational price calibration.

## Controlled route experiments

The small control uses two prespecified timed routes through a bounded 5 × 7 SIC grid and the production hazard and replay code. A restricted central band separates the detours. Simulated SIC stays within physical bounds and below the research vessel’s limit in each realization. A shared latent regime shifts the relative SIC of the two bands as the simulated field evolves. The pre-departure reading is taken at hour 2, and departure is at hour 4. Sensor noise has a standard deviation of 0.045 SIC fraction. An off-route patch varies independently and has higher reading spread under the same SIC units. These are stylized ice fields with prescribed spatial and temporal dependence.

For each design, separate seeded streams generated 256 fit members and 384 held-out episodes. Cost multipliers of 0.5, 1, 2, 5, and 10 used the same routes, fit members, held-out episodes, and random acquisition choices. The three designs vary the strength of the early indicator or the mean difference between corridors. All controlled selections passed the modeled constraints.

Results at the reference costs, with regret in severity-hours and total acquisition cost in severity-hours equivalent:

| Design | Policy | Mean regret | Mean regret with cost | Readings | Total cost | Route changes |
|---|---|---:|---:|---:|---:|---:|
| Persistent regime | None | 1.994 | 1.994 | 0 | 0 | 0 |
| Persistent regime | Random | 0.689 | 0.796 | 384 | 41.44 | 138 |
| Persistent regime | Maximum uncertainty | 1.994 | 2.074 | 384 | 30.72 | 0 |
| Persistent regime | Decision-aware | 0.352 | 0.472 | 384 | 46.08 | 205 |
| Weak early indicator | None | 1.693 | 1.693 | 0 | 0 | 0 |
| Weak early indicator | Random | 1.384 | 1.492 | 384 | 41.44 | 148 |
| Weak early indicator | Maximum uncertainty | 1.693 | 1.773 | 384 | 30.72 | 0 |
| Weak early indicator | Decision-aware | 1.311 | 1.431 | 384 | 46.08 | 220 |
| Dominant southern corridor | None | 0 | 0 | 0 | 0 | 0 |
| Dominant southern corridor | Random | 0 | 0.108 | 384 | 41.44 | 0 |
| Dominant southern corridor | Maximum uncertainty | 0 | 0.080 | 384 | 30.72 | 0 |
| Dominant southern corridor | Decision-aware | 0 | 0 | 0 | 0 | 0 |

Decision-aware mean net regret reductions relative to no acquisition were 1.522 and 0.262 severity-hours per episode in the two designs with a decision-relevant signal. At 5× and 10× costs it skipped the weak reading and tied no acquisition. It skipped readings at every tested cost when the southern corridor dominated. Maximum uncertainty always chose the off-route patch, leaving route choices unchanged while incurring cost.

The measured route and loss preparation took about 1.8–2.5 seconds per Weddell route pool in the recorded run. For the three small controls, each base-cost policy evaluation over 384 episodes took 0.4–4.5 ms, including metric aggregation. The timing artifact separates route setup, shared conditioning, choice construction and policy evaluation. These are single-run wall-clock measurements, with no actual sensing or acquisition latency.

## Historical evidence and reproducibility

This experiment uses no Antarctic observations. The Weddell fixture and the new SIC controls are synthetic. Existing Antarctic retrospective evidence does not provide matched, issue-time readings and route outcomes with known acquisition costs sufficient to estimate C3's historical benefit. Any claim of navigation benefit remains limited to the specified simulator and action set. [Historical route validation](historical_route_validation.md)

```sh
python -m scripts.evaluate_voi_ablation
python -m scripts.evaluate_voi_ablation --output /tmp/polaris-phase6-repeat
cmp data/evaluation/phase6/voi_ablation.json /tmp/polaris-phase6-repeat/voi_ablation.json
pytest -q tests/test_voi_ablation.py
```

[Versioned configuration](../configs/voi_ablation.json) · [Evaluation results](../data/evaluation/phase6/voi_ablation.json) · [Measured runtimes](../data/evaluation/phase6/voi_runtime.json)
