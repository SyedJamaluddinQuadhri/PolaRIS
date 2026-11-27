# Historical SIC evidence-policy comparison

Across **156 matched attempts per policy**, hazard-only routing (B2) selected 38 schedules that failed the strict evidence check. Evidence-aware routing (B3) selected zero. The paired difference was **−24.36 percentage points per attempt**. It came entirely from abstention on stale SIC. All 38 B2 selections carried an exclusion warning and their public forecast exposure was unavailable.

| UTC issue | Attempts per policy | Selected B2 / B3 | Unsupported B2 / B3 | Abstained B2 / B3 | Jointly verified |
|---|---:|---:|---:|---:|---:|
| 00:00 | 78 | 26 / 0 | 26 / 0 | 52 / 78 | 0 |
| 14:00 | 78 | 26 / 14 | 12 / 0 | 52 / 64 | 14 |
| Both | 156 | 52 / 14 | 38 / 0 | 104 / 142 | 14 |

Among selected routes, 38/52 B2 and 0/14 B3 schedules failed the strict evidence check. Both policies issued a low-confidence warning on the 14 eligible selections. Both rejected all 104 attempts in the two predefined corridors, where an endpoint exceeded the ice-capable vessel limit. Each selected route used the training-selected control. The 14 verified pairs came from seven dates, two objectives and one clock. Both methods chose identical timed paths there, giving a paired difference of zero in observed daily SIC exposure and zero in planned ETA. The remaining 142 attempts supplied no paired exposure comparison. All 38 B2-only paths also had zero observed daily SIC exposure. The stricter policy removed unsupported advice at a cost of 38 additional abstentions; this sample demonstrates no observed reduction in exposure.

The experiment used the archived daily grids, fitted issue clock, control selection and single-member historical solver. Both searches saw the same admissible vintage and physical constraints. The comparator alone could traverse evidence-excluded cells, and every selected schedule was independently checked on the strict graph. Both decisions were fixed before scoring later daily SIC. All 156 newly computed B3 decisions agreed with the frozen strict replay, including the public forecast, verification and SIC source digest. Day-mean observations and planned ETA cannot establish realized ship travel or collision risk. Repeated objectives, issue clocks, and input vintages preclude interpreting 156 decisions as independent episodes.

Run `python -m scripts.evaluate_historical_policy` from the repository root. The JSON includes each policy's warnings, reasons for abstaining, timed path (row, column, two-hour lead index), observed exposure, paired estimates and denominators. [Case-level results](../data/evaluation/scientific_validation/c2_sic.json) · [Study design](SCIENTIFIC_VALIDATION_PROTOCOL.md)
