# Value of information in sequential navigation

**SYNTHETIC / CONTROLLED SIMULATION**

For the finite, uniformly weighted ensemble, member \(i\) has prior probability \(p_i=1/N\). Each candidate observation has declared likelihood \(q_{iy}=P(Y=y\mid i)\), and predictive mass \(P_y=\sum_i p_iq_{iy}\). For positive \(P_y\), the posterior weight is \(p_iq_{iy}/P_y\), and its effective member count is the reciprocal sum of squared weights. Erasure is an explicit outcome. The joint request combines conditionally independent binary channels and a common erasure. Exact summation over two or four successful categories plus erasure avoids nested Monte Carlo noise. It does not remove error from coarse signals, finite ensembles, or model misspecification.

For a fixed common action set and severity-hour loss matrix \(L_{ai}\), gross EVSI is
\[
\min_a \sum_i p_i L_{ai} - \sum_y P_y\min_a \sum_i (p_i q_{iy}/P_y)L_{ai}.
\]
The fixed set includes feasible suffixes on the bounded candidate menu and an unresolved-suffix action represented by the Phase 6 incomplete-voyage penalty. Unavailable suffixes cost more than that penalty in the estimator. Pure EVSI uses the same loss matrix across all outcomes. The minimum over posterior actions can always choose the prior action, which proves nonnegativity in this setting.

V4 uses a separate immediate calculation where accepted evidence can enlarge the feasible set. V5 scores successful and erased outcomes on the delayed suffix and subtracts acquisition cost and estimated waiting exposure plus the Phase 6 per-hour wait charge. This is a finite expected-loss decision model with a phase-specific terminal proxy. It is distinct from the immediate, fixed-action EVSI theorem. Forecast timing and risk-sensitive route generation still use the existing PolaRIS balanced objective and CVaR₉₀. At an accepted observation, ranking the supported subset uses posterior expected severity-hours. The whole-voyage endpoint is realized proxy loss. No CVaR-based EVSI claim is made.

In the exact loss matrix `[[0,2],[2,0]]` a perfect signal gives gross EVSI 1, an uninformative signal gives 0, and a perfect signal erased 25% of the time gives 0.75. A deterministic constant signal and a signal that leaves all optimal decisions unchanged each give 0. Tests also verify normalization and selection of no query when delay or the cost budget removes its value. [Implementation](/workspace/polaris/polaris/observation_value.py)
