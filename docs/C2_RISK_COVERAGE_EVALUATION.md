# C2 risk–coverage evaluation

**SYNTHETIC / CONTROLLED SIMULATION**

Across 336 matched attempts, B3 reduced unsupported selections by 44.94 percentage points (95% interval 43.75 to 46.13) and lost 44.94 points of availability (95% interval 43.75 to 46.13). B3 abstention was 49.70% (95% interval 48.51 to 50.89). B2 abstention was 4.76% in every resample because all failures occurred in the fixed missing-numerical-forcing stratum. Intervals resample whole episodes within each registered regime, keeping the experimental mixture fixed. They do not represent Antarctic failure prevalences.

B3's mean realized loss among accepted routes was 4.38395 severity-hours. B2's mean over all its accepted routes was 4.63422. On the 169 jointly accepted episodes the schedules and realized losses were identical, with paired B2 minus B3 loss **0.00000** and interval **[0, 0]**. That interval reflects exact within-sample ties. B2-only episodes averaged 4.91432. All replayed routes complied with the modeled truth constraints.

The table compares equal fractions of the original 336 attempts by retaining the lowest forecast CVaR recommendations independently for each policy. The populations can differ at each row. Use the joint comparison above for an identical-case treatment contrast.

| Common coverage | B2 mean realized loss | B3 mean realized loss |
|---:|---:|---:|
| 12.5% | 3.873 | 3.621 |
| 25.0% | 3.835 | 3.555 |
| 37.5% | 3.804 | 3.626 |
| 50.3% | 3.830 | 4.384 |

The apparent advantage switches as coverage rises. An exploratory decision cost adds a fixed charge only for abstentions. At costs 1 and 3, B3 has lower mean decision cost. At costs 6 and 10, B2 has lower mean cost. These are hypothetical severity-hour equivalents with no operational value estimate. Abstentions retain null realized loss in the episode ledger.

This experiment supports a reliability–availability tradeoff. It did not establish reduced realized loss on the same accepted cases. Coverage targets and update costs require independent operational evidence. [Machine-readable contrasts](../data/evaluation/scientific_validation/c2_controlled/results.json)
