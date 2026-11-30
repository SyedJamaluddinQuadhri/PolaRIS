# Sequential navigation evaluation

**SYNTHETIC / CONTROLLED SIMULATION**

Across 184 independent held-out episodes, R4 increased mean loss by 0.55993 severity-hour equivalents against R0. The registered R0 minus R4 paired 95% interval is −0.63207 to −0.49633. Bootstrap resampling preserves the 23 stratum sizes and pairs whole episodes. Secondary comparisons are descriptive.

| Policy | Mean loss | Loss CVaR₉₀ | Completed | Mean arrival if completed (h) | Mean distance (km) | Mean waiting (h) | Reviews / switches |
|---|---:|---:|---:|---:|---:|---:|---:|
| R0 | 5.4466 | 10.6527 | 176/184 | 13.20 | 194.62 | 0.63 | 0 / 0 |
| R1 | 5.4544 | 10.4929 | 177/184 | 13.42 | 195.16 | 0.72 | 209 / 9 |
| R2 | 5.4466 | 10.6527 | 176/184 | 13.20 | 194.62 | 0.63 | 0 / 0 |
| R3 | 6.0044 | 11.4178 | 176/184 | 14.90 | 194.70 | 2.20 | 160 / 1 |
| R4 | 6.0065 | 11.4389 | 176/184 | 14.90 | 194.62 | 2.20 | 160 / 0 |

| Comparator minus R4 | Mean | Median | 95% interval | R4 lower / higher / tied |
|---|---:|---:|---|---:|
| R0 | −0.55993 | 0 | −0.63207 to −0.49633 | 0 / 24 / 160 |
| R1 | −0.55212 | 0 | −0.62553 to −0.48497 | 9 / 31 / 144 |
| R2 | −0.55993 | 0 | −0.63216 to −0.49121 | 0 / 24 / 160 |
| R3 | −0.00211 | 0 | −0.00632 to 0 | 0 / 1 / 183 |

R4 requested evidence at 144 decisions in three stale or missing observation families. Each family accounts for eight higher-loss voyages versus R0. The extra waiting explains the dominant effect and produced no completion or constraint-violation advantage. Every policy accumulated one traversed-edge truth violation. The biased-track stratum produced all eight R4 incompletions. R2's thresholds never fired under the tested settings. R1 gained one completion and lower tail loss with slightly higher mean loss. Changing the switch charge from zero to 0.50 while keeping actions fixed did not reverse the R0–R4 ranking.

The one-leg hindsight diagnostic marked six of nine R1 switches and the sole R3 switch beneficial, with zero classified harmful. Three R1 switches retained the same immediate leg. R1 had 200 reviews without an executed switch, R3 had 159 and R4 had 160. These are review overhead counts. They include valid warnings, blocked routes and timeouts, so they cannot all be called unnecessary. R4 suppressed the single R3 switch, whose episode then had worse full-voyage loss. No switch meant no oscillation for R4, with insufficient variation to isolate a cooldown effect. Scenario-specific regret for a missed switch beyond the observed policy comparisons requires per-decision counterfactual voyage rollouts.

The risk penalties, scenario incidence, simulation sensor, and evidence-release times are controlled assumptions. The result establishes an availability cost in this simulation. It does not establish what evidence waits are worthwhile at sea. [Per-episode data](../data/evaluation/scientific_validation/sequential/results.json)
