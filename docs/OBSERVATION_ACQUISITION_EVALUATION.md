# Observation acquisition evaluation

**SYNTHETIC / CONTROLLED SIMULATION**

The first eligible waypoint between hours 8 and 18 is the single request opportunity. All policies receive the same nominal forecast and service menu, with independent predictive and verifying streams and deterministic per-action observation draws. A request explicitly holds the vessel at its current waypoint. The original voyage engine charges exposure plus wait cost, and the acquisition price is charged once on both success and erasure. The model conditions at release time and can commit a feasible suffix from the then-current graph. Later decisions return to the common periodic backbone.

O1 observes SIC across the cropped study grid. O2 observes one tracked iceberg in EPSG:3031. O3 and O4 use the northward wind and current components. The existing environment represents those vectors uniformly across the cropped region. O5 combines O1 and O2. The binary categories compare the acquired signal with the request-time forecast median. Nominal flip and erasure parameters are frozen. The unreliable stratum uses actual classification sensitivity 0.55 and erasure probability 0.45 while retaining the nominal prediction model. An accepted SIC product supplies observed-grid support, and a timestamped iceberg observation supplies target freshness. Those raw fields do not replace numerical forecast members. This deliberately separates evidence eligibility from numerical assimilation.

| Cost multiplier, fixed actions | V0 | V3 | V5 |
|---:|---:|---:|---:|
| 0 | 6.377 | 6.605 | 6.748 |
| 1 | 6.377 | 6.632 | 6.763 |
| 2 | 6.377 | 6.659 | 6.777 |

At fixed decisions, removing the acquisition fee leaves V5 worse by 0.371. In the delayed stratum, V5 requested zero and tied V0. The fixed SIC schedule requested in all eight and increased mean loss by 2.238. In the tripled-price and unreliable strata V5 also requested zero. The fixed SIC schedule had mean increases of 0.603 and 0.805 respectively. These families vary environmental conditions as well as delivery or pricing. The between-family outcomes do not isolate a causal price or delay effect. The fixed-trajectory multiplier table isolates only the price term, without rerunning selection.

V5 requested nothing in the near-independent, strongly coupled, underdispersed, overdispersed and biased-track strata. These limited sensitivity controls therefore show no change in selected acquisition. Different latent weather draws and small family sizes limit coupling or ranking inference. The same finite ensemble supplies the likelihood and route loss; exact summation removes outcome integration noise, while repeated-ensemble ranking stability and external calibration remain unverified. The one-request budget cannot establish diminishing returns for repeated queries.

The operation was timed 672 times, including no-request policies for comparable diagnostics. Median estimator setup plus menu scoring was 20.3 ms, and p95 was 199.8 ms on the recorded host. Timing is separate from the byte-replayed scientific result. [Frozen action attributes](../configs/phase7_voi.json) · [Runtime](../data/evaluation/scientific_validation/observation_acquisition/runtime.json)
