# Five-minute demonstration

Build the dashboard and cache dependencies while online. Start with `./scripts/demo.sh` and open `http://127.0.0.1:8765`. Run `python -m scripts.verify_offline_demo` on Linux to rehearse with server egress blocked. The [readiness report](phase7_readiness.md) has the verified commands and remaining blockers.

1. **0:00–0:45.** Open Navigation. Show the Weddell Sea projected grid, two vessel profiles, and modifiable origin and destination. The status badge identifies the offline synthetic simulation.
2. **0:45–1:30.** Step through 0–72 h. Switch between observed and forecast sea ice, threshold frequency, evidence class and observation age. Click a cell to inspect it and toggle the tracked iceberg ensemble.
3. **1:30–2:30.** Compare the four route modes and switch between coupled and independent scenarios. Explain that convergence on the same corridor is a possible result. Show expected exposure and path-level CVaR for the selected vessel.
4. **2:30–3:35.** Select **Lower exposure** and apply **Correct iceberg position**. Review the previous dashed route, updated solid route, trigger, and holding-iceberg-fixed replay. Reset, select **Balanced**, and apply **Withhold sea-ice observations** to show an evidence-driven route change. Aged iceberg observations exercise the retain-with-warning case.
5. **3:35–5:00.** Open Research. Show the prescribed iceberg comparisons, issue-time SIC age, and the frozen midnight replay abstentions. Point out the different provenance labels. If asked about the later results, use the [historical SIC replay](historical_route_validation.md), [routing correctness](routing_correctness.md), and [exploratory VOI](decision_aware_information.md) reports. The prototype supports research decisions in a simulated corridor.
