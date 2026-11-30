# Controlled coupling replication

## SYNTHETIC / SIMULATION

Registration `276b841` compares seeds 59 and 26059 on the existing C1 simulator. Each run uses the same 24 held-out truth blocks, four designs, two vessels, three tail weights and three independent-pairing controls. Every comparison preserves the SIC, wind and current fields and the multiset of complete iceberg trajectories. Both optimizers rerank a common candidate union. Summaries use paired realized route exposure; lower favors coupling.

| Members | Seed | Lower | Tied | Higher | Different timed path | Mean exposure difference | Conditional bootstrap 95% interval |
|---:|---:|---:|---:|---:|---:|---:|---|
| 24 | 26059 | 1 | 71 | 0 | 1 | -0.00497 | -0.00606 to -0.00386 |
| 24 | 59 | 1 | 71 | 0 | 1 | -0.00497 | -0.00606 to -0.00386 |
| 12 | 26059 | 2 | 69 | 1 | 3 | -0.00914 | -0.01134 to -0.00687 |
| 12 | 59 | 0 | 72 | 0 | 0 | +0.00000 | +0.00000 to +0.00000 |

The 24-member fits exhaust the same 24 blocks without replacement. Changing seed reorders members and changes the independent pairings. Both seeds changed one decision, the corrected east–west research-vessel route at tail multiplier 3. Its paired realized exposure decreased by 0.358 and route CVaR decreased by 0.491, with equal realized constraint-violation counts.

After observing this composition constraint, we registered the 12-member supplement at `9e61760`, before running either smaller ensemble. Smaller draws use genuinely different subsets. Seed 59 gave only ties. At seed 26059, two comparisons favored coupling and one favored independent pairing. All three common-candidate decisions changed at tail multiplier 3. This dependence on the forecast sample and tail objective limits generalization.

The 72 decisions per run reuse truths, corridors and vessels. The bootstrap interval resamples shared simulator truth blocks conditional on these settings. Historical joint eligibility remains zero. The simulation cannot establish an Antarctic route-decision benefit.

### Reproduce

```bash
python -m scripts.replicate_coupling
python -m scripts.replicate_coupling --subset
```

[24-member reports](../data/evaluation/scientific_validation/coupling_replication/) · [12-member reports](../data/evaluation/scientific_validation/coupling_subset_replication/)
