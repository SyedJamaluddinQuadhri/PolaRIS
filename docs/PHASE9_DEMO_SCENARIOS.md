# SIH demonstration scenarios

Every interactive example uses the packaged synthetic environment. Archived voyage IDs refer to fixed independent Phase 8 worlds.

| Demonstration | Controls | Outcome to inspect |
|---|---|---|
| Vessel-aware planning | Navigation → Research vessel or Ice-capable vessel | Inspect backend limits and compare the offered routes. |
| Uncertainty | Navigation → deterministic, independent and coupled. Replay 12 → S1/S2 | Compare route geometry, forecast exposure and possible agreement. |
| Evidence deterioration | Navigation → Withhold sea-ice observations or Age iceberg observations → Apply simulated update | Inspect warnings, route switching or retention. |
| Dynamic replanning | Navigation → Correct iceberg position. Replay episode 22 → S5 | Inspect pre-departure correction and a recorded at-sea suffix switch after delivery. |
| Observation value | Navigation → Evaluate observations. Replay episode 0 or 16 | Compare skipped acquisition with a positive modeled net request. Episode 16 illustrates evidence recovery; its realized voyage loss does not establish acquisition benefit. |
| Integrated voyage | Replay episode 22, 20, 36 or 49 | Inspect arrival, an unavailable product, incomplete voyage, or a forecast service outage, respectively. |

Reset replay returns the planner to the initial release. Reset voyage returns playback to the first decision at the selected episode and policy. Re-selecting a scenario reloads the six matched logs. Observation estimates may be expanded once playback reaches their recorded decision opportunity.
