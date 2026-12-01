# Integrated component comparisons

Comparisons use complete paired voyages in the same 60 worlds. Positive comparator-minus-S5 loss favors S5. Each interval in the [generated table](../data/evaluation/scientific_validation/integrated/report.md) resamples complete voyages within family. S0 versus S5 was primary. Component contrasts are descriptive, with no multiplicity correction.

| Modification to S5 | Mean comparator minus S5 | Interpretation |
|---|---:|---|
| Shuffle forcing trajectories relative to SIC | 0.0000 | All 60 total losses tied. Phase 4B occasionally changed routes on its other menu. |
| Relax evidence gates | −0.8574 | Fewer waits and no active requests. The acquisition policy can itself respond to improved route availability. |
| Disable periodic review | −0.0379 | Observation delivery can still authorize a new suffix. |
| Disable active acquisition (S4) | −0.2812 | Eight requests, eight higher-loss voyages and 52 ties. Seven products authorized routes. |
| Remove tail weight from balanced candidate ranking | +0.0426 | Three voyages favored the original ranking. Candidate generation retains its common tail-sensitive search. |
| Use the Phase 7 uncertainty heuristic | +0.3852 | The heuristic requested 56 times versus eight for S5. S4 still outperformed S5. |

All variants completed 58 voyages. No traversed edge violated modeled truth constraints in this sample. The physical vessel guard, graph search budget and routine release schedule were shared. Decisions can lead to different future waypoints and review counts. Matching the search rules does not equalize realized computational work. A production-wide removal of all tail calculations or a globally optimal replan has not been evaluated. Phase 5's separate evidence criterion found fewer unsupported selections and substantial availability loss. Phase 8 measures voyage cost rather than relabeling a stopped vessel as a supported navigation success.
