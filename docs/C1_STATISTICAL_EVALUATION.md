# C1 statistical evaluation

**SYNTHETIC / CONTROLLED SIMULATION**

## Confirmatory comparison

The registered strong-dependence reference had 48 paired episodes and zero abstentions. B1 minus B2 mean realized loss was **+0.003482 severity-hours**, with median **0** and paired percentile 95% interval **−0.000992 to +0.011788**. The bootstrap draws 10,000 samples of complete independent episodes with replacement. Sensitivity comparisons reuse the same episodes and are descriptive. The confidence interval includes zero. Only five effects were nonzero, so tail quantiles of the bootstrap are sensitive to those episodes.

Coupling changed 5/48 timed routes. B2 performed better in 2/48 episodes and B1 performed better in 3/48. The other 43 routes were identical and gave exactly the same realized loss. Predicted route CVaR differed in all 43 same-route cases. Realized CVaR across the episodes was identical for all three methods at 5.7592 severity-hours. No selected reference route violated constraints in the corresponding strong-regime truth. The mean paired difference was 0.126 paired standard deviations.

| Method | Mean realized loss | Mean predicted CVaR₉₀ | Realized CVaR₉₀ | Mean distance (km) | Mean ETA (h) |
|---|---:|---:|---:|---:|---:|
| B0 deterministic | 3.68078 | 3.28480 | 5.75921 | 634.619 | 40.000 |
| B1 independent SIC and forcing bundle | 3.68030 | 5.25979 | 5.75921 | 634.619 | 40.000 |
| B2 coupled | 3.67681 | 5.58823 | 5.75921 | 634.925 | 40.042 |

Forecast CVaR ranks the upper tail across members within one issue. Realized CVaR ranks the upper tail across independent verifying episodes. B0 has one forecast member, so its nominal forecast CVaR equals that member's loss. Its distance and timing may differ from B1 and B2 because it supplies its own SIC to the vessel motion model.

## Exploratory comparisons

Each regime includes 48 episodes. Correlations average the within-ensemble Pearson correlations at final lead. Routes use the same reference settings.

| Dependence regime | SIC–southward current, B1 / B2 | SIC–southward iceberg displacement, B1 / B2 | Different timed routes | Mean realized B1 − B2 | B1 − B2 realized CVaR₉₀ |
|---|---:|---:|---:|---:|---:|
| Opposing | .012 / −.738 | .019 / −.129 | 4/48 | +.00047 | .00000 |
| Near-independent | −.048 / −.007 | −.046 / −.010 | 4/48 | −.00059 | −.00307 |
| Weak | .003 / .210 | −.009 / .051 | 2/48 | −.00042 | .00000 |
| Moderate | −.037 / .527 | −.026 / .129 | 3/48 | −.00001 | −.00257 |
| Strong | .009 / .837 | .005 / .170 | 5/48 | +.00348 | .00000 |

Coupling changes SIC–forcing correlation strongly and terminal iceberg displacement more modestly. Drift integrates prior forcing and its own residual velocity. Predicted tail changes also coexist with identical additive expected losses on fixed paths. Removing the tail term yielded identical B1/B2 decisions in all 240 episodes. At three times the tail weight, strong coupling instead yielded **−0.03202** mean realized difference. The 48 h arrival gate reproduced the reference decisions. The ice-capable vessel and shorter northeast corridor produced identical B1/B2 routes in every episode under their respective registered settings.

For strong dependence, the mean contrast was **−.00035** at SIC spread factor 0.7, **+.00348** at original spread, and **+.00374** at factor 1.3. Route disagreement was 18.8%, 10.4%, and 4.2%. Neither the widths nor the spread factors establish an Antarctic calibration. Across the tested strata, some paired losses favored B1. Coupling benefit did not generalize.

Runtime measurements aggregate the field construction, candidate replay and route-ranking calls for each method. B0 used 11.20 seconds, B1 used 26.32 seconds, and B2 used 26.61 seconds over 3,120 measured calls each. These totals share the same experiment run and omit truth replay. The timings depend on the host and are excluded from the deterministic results comparison. [Per-episode results](../data/evaluation/scientific_validation/c1_controlled/results.json) · [Runtime data](../data/evaluation/scientific_validation/c1_controlled/runtime.json)

## Interpretation

Controlled dependence changed predicted tail risk and sometimes changed decisions. The primary estimate gives no statistically supported reduction in realized route loss. The fixed route menu, finite forecast ensembles, specified forcing process, and conditional research-vessel setup limit inference. Historical C1 requires contemporaneously available SIC and forcing, timestamped same-iceberg verification over the route horizon, and independently observable route outcomes on eligible joint episodes. The strict historical ledger still contains zero episodes. [Design and reproduction](C1_CONTROLLED_COUPLING_EXPERIMENT.md)
