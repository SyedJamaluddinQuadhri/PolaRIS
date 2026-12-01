# Phase 9 release decision

Proceed with **offline research demonstration and dashboard integration**. The full system increased mean loss, and its sample upper-tail loss also increased. Keep fixed-route and no-acquisition policies visible in the demonstration.

| Subsystem | Classification | Basis |
|---|---|---|
| Cached ingestion and provenance | READY WITH DOCUMENTED LIMITATIONS | Source hashes, masks and clocks can be checked offline. Original release evidence is incomplete for iceberg data. |
| Historical SIC point forecasts | READY WITH DOCUMENTED LIMITATIONS | Strict persistence reproduced; CNN hindcast MAE exceeded persistence. |
| Operational uncertainty calibration | SCIENTIFICALLY UNVALIDATED | Undercoverage in November and varied retrospective seasonal coverage. |
| Iceberg and joint route verification | BLOCKED BY MISSING EVIDENCE | No eligible clocked joint endpoints or independent route outcomes. |
| Copied and shuffled forcing ensembles | READY FOR DEMONSTRATION | Coherent member bundles and paired worlds; general coupling benefit unestablished. |
| Vessel constraints and routing | READY WITH DOCUMENTED LIMITATIONS | Small-grid feasibility agreed; candidate search has unresolved optimality gaps. |
| Evidence control and replanning | READY WITH DOCUMENTED LIMITATIONS | Explicit waits, warnings and stop outcomes. Some metadata conflicts still pass the gate. |
| Active acquisition policy | SCIENTIFICALLY UNVALIDATED | Exact finite-model EVSI works; active acquisition increased net realized loss against no acquisition. |
| Offline API, replay, browser | READY FOR DEMONSTRATION | Actual application and Chromium workflow passed; source records preserve seeded outcomes. |
| Public deployment | NEEDS ENGINEERING CORRECTION | Durable session handling, access controls, enforceable resource deadlines, deployment load, advisory review and venue rehearsal remain open. |

A suitable next milestone is a read-only Phase 9 dashboard comparison of S0, S4 and S5 on the same voyage, showing observation cost, cumulative exposure and the timing of waits. Validate the deployed stack under service outage and corrupt artifact conditions before external release. A separate research study could explicitly compare waiting for the next routine release against paying for an observation. The current holdout cannot be used again as a fresh confirmatory test.
