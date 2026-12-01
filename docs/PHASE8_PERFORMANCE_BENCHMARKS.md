# Performance of the research configuration

Linux x86-64, Intel Xeon Platinum 8573C, Python 3.12.14, NumPy 2.3.5. Timings use a monotonic clock. Reproducibility checks exclude host-dependent measurements. The ensemble scaling runs use separate single processes on the 16 × 24 demo grid. Each row is one measurement; no latency service level follows from it.

| Members | Fixture read ms | Ensemble ms | Hazard ms | Evidence query ms | Search ms | CVaR on candidates ms | Peak RSS MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 1.534 | 2.709 | 19.706 | 0.074 | 607.195 | 0.014 | 118.7 |
| 24 | 1.916 | 14.036 | 17.260 | 0.091 | 621.043 | 0.018 | 128.3 |
| 48 | 1.840 | 44.690 | 54.637 | 0.084 | 619.652 | 0.092 | 149.6 |

| Voyage variant | Median ms | p95 ms |
|---|---:|---:|
| S0 | 53.78 | 560.38 |
| S1 | 52.90 | 559.09 |
| S2 | 53.01 | 517.51 |
| S3 | 53.15 | 599.97 |
| S4 | 27.69 | 1510.63 |
| S5 | 39.02 | 1004.46 |

Integrated experiment peak RSS was 212.0 MiB while retaining all logs. In S5 the median timed candidate search took 6.19 ms and median acquisition menu evaluation took 21.12 ms. Voyage timings include all executed waypoint calls and omit shared world setup and representation construction. The runtime ledger also records world setup separately. On the regional demo, candidate generation dominated the measured components. The different ensemble sizes share one grid; concurrent request capacity and geographic scaling remain unmeasured.

[Timing samples](../data/evaluation/scientific_validation/integrated/runtime.json) · [Cold-process measurements](../data/evaluation/scientific_validation/integrated/scaling.json)
