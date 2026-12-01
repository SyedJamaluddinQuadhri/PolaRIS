# Scientific claims audit

Evidence levels refer to the actual evaluation population. The 95% intervals for simulation contrasts condition on the prespecified scenario mixture. The historical archive and December 3 reservation have separate roles.

| Claim | Evidence and sample | Estimate and interpretation | Status |
|---|---|---|---|
| Strict SIC point forecast improves on persistence | STRICT HISTORICAL REPLAY. 20 issue dates across 2 windows. | Paired MAE and RMSE differences zero; same point forecast. Daily targets overlap. | unsupported |
| Frozen CNN improves SIC MAE | RETROSPECTIVE HINDCAST. 12 test dates. | CNN vs persistence MAE 0.0138/0.0128, 0.0247/0.0211, 0.0350/0.0273. Historical forcing and final-product availability differ from strict replay. | unsupported |
| 80% SIC intervals are calibrated | STRICT HISTORICAL REPLAY. 7/7/6 issue dates. | Coverage 54.3%, 51.7%, 47.4% by horizon. Retrospective seasonal improvements in aggregate interval score coexisted with worse mixed-ice coverage. | unsupported |
| Measured iceberg drift verifies exact-hour skill | RETROSPECTIVE HINDCAST. 11/7/5 date-spaced endpoints from two test icebergs. | Wind-plus-current errors 12.31, 21.90, 32.91 km. Stationary 5.72, 4.85, 4.53 km. Absent observation hours, missing release clocks, prescribed future forcing. | not evaluable |
| Coupling reduces realized navigation loss | SYNTHETIC / CONTROLLED SIMULATION. 48 strong-dependence episodes / 240 across regimes. | B1 minus B2 +0.003482 severity-hours; five route disagreements. 95% interval [-0.000992, 0.011788]. Simulated forcing and restricted route menu. | unsupported |
| Evidence gating reduces unsupported selection | SYNTHETIC / CONTROLLED SIMULATION. 336 attempts. | Unsupported per attempt reduced 44.94 percentage points; availability fell equally. 95% interval [43.75, 46.13]. 64 residual unsupported strict selections. Same-route accepted loss unchanged. | partially supported |
| Dynamic R4 reduces cumulative voyage loss | SYNTHETIC / CONTROLLED SIMULATION. 184 episodes. | R0 minus R4 = -0.55993. 95% interval [-0.63207, -0.49633]. Wait penalties and sparse route switching dominate. | unsupported |
| Active acquisition improves net voyage utility | SYNTHETIC / CONTROLLED SIMULATION. 120 episodes. | V0 minus V5 = -0.386. 95% interval [-0.433, -0.326]. Valuation ignores routine future releases in its terminal approximation. | unsupported |
| Search optimizes whole-route CVaR globally | ENGINEERING / EXACT SYNTHETIC REFERENCE. 32 feasible objectives, 9 grids. | 30 matched objectives, worst gap 17.44%. Separate evidence-mask stress case 20.48%; no global error bound. | unsupported |
| Full system reduces held-out voyage loss | SYNTHETIC / CONTROLLED SIMULATION. 60 independent voyages. | S0 minus S5 = -0.82271. 95% interval [-0.97982, -0.66986]. One research-vessel corridor; four episodes per family. | unsupported |
| Offline navigation supports an integrated demonstration | ENGINEERING. 60 worlds, 11 variants, 9 browser tests. | 58/60 completions in every variant. Explicit incomplete outcomes. Single host; no live acquisition, independent field trial or deployment load test. | supported |
| Joint Antarctic route utility has been established | STRICT HISTORICAL REPLAY. 96 date-spaced pairs, 7 IDs. | Zero exact retrospective and zero strict joint cases. Independent verified route outcomes unavailable. | not evaluable |

The census contained 116,720 original date-spaced pairs from 162 iceberg IDs. In the bounded development ledger, 32 pairs at each nominal 1-, 2- and 3-day spacing had all three environmental components. All 96 lacked the clocks needed for exact-hour verification. This leaves zero strict joint route cases and zero exact retrospective joint cases, alongside legitimate calendar-spacing hindcasts. Physical Antarctic route benefit remains unevaluable.

[Structured matrix with individual sources](../data/evaluation/scientific_validation/integrated/claims.json)
