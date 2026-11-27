# Phase 2 historical route validation

The archived midnight replay reproduced **78 abstentions**. A fixed 14:00 UTC schedule, selected using training releases alone, produced **seven verified SIC-only routes per objective** in the training-selected corridor. The two predefined corridors remained blocked. Both schedules used the same 13 held-out dates, endpoints, vessel, 120-hour SIC age limit and 72-hour route horizon.

## Why the archived attempts failed

The 13 issues were at 00:00 UTC from 16 through 28 October 2026. Eight issues used a grid whose coverage ended exactly **120 hours and one second** before issue. The other five used a grid 144 to 240 hours old plus one second. The 18–23 October grids were backfilled on 29 October, after the last test issue. The evaluator now retains full timestamp precision when applying the existing strict cutoff.

| Failure or outcome | 00:00 UTC | 14:00 UTC |
| --- | ---: | ---: |
| Attempts | 78 | 78 |
| Stale SIC at issue | 78 | 36 |
| Blocked endpoint | 78 | 64 |
| Vessel SIC limit at one or both endpoints | 52 | 52 |
| Missing eligible SIC vintage | 0 | 0 |
| Missing SIC at an unmasked endpoint | 0 | 0 |
| Geographic masking at an endpoint | 0 | 0 |
| Graph disconnection with eligible endpoints | 0 | 0 |
| Connected graph with no route within the horizon | 0 | 0 |
| Timed searches attempted | 0 | 14 |
| Routes planned and verified against observed daily SIC | 0 | 14 |

The failure counts overlap. At midnight the outer-peninsula goal and both Weddell crossing endpoints also reached or exceeded the vessel SIC limit of 0.87. The absence of timed searches means the original failures were endpoint and evidence rejections. The per-case spatial diagnostics record when endpoint exclusions prevent a connectivity check at a given layer.

## Alternative schedule and observed outcomes

The release-aligned schedule uses the median UTC release clock time among 26 vintages available during the training issue window, rounded up to the first two-hour boundary. That rule yields 14:00 UTC. The fixed hour is then applied to every original held-out issue date. No route outcome, test observation value, or test release time is used to fit the hour. At each issue the evaluator independently chooses the most recent admissible vintage.

| Corridor | Fast objective | Lower SIC exposure objective | Paired verification |
| --- | --- | --- | --- |
| Outer peninsula | 0/13 | 0/13 | No paired routes |
| Weddell crossing | 0/13 | 0/13 | No paired routes |
| Training-selected control | 7/13 | 7/13 | Seven pairs, 350 km and 28 h each. Mean observed SIC exposure was 0 index-hours for both. |

The seven successful issue days used SIC aged 110 hours and one second at departure. Six later issue days were still stale at 14:00 UTC. The objective comparison showed zero measured exposure and ETA difference on the control. The experiment uses real grids and model-planned paths. Its outcomes are limited to sea ice in this corridor and period.

## Provenance and verification

The source cutoff is the latest of coverage end, creation time and retained HTTP Last-Modified. The reader checks the source records against the cube timestamps, reconstructs the chronological split and verifies the chosen vintage for every archived index row, including training. A separate raw check matched all 80 retained source file SHA-256 digests and verified embedded timestamps on all 79 daily grids. The release metadata give a conservative cutoff for the retained vintage. Original service uptime was outside this audit.

Freshness is assessed at issue, as specified by the existing policy. Forecast severity then uses persistence along the published timed path. The scoring step uses observed daily SIC on that unchanged schedule and returns unavailable if any sampled observation is missing or invalid. A daily mean can include time before departure. The planner only reads the selected issue-time grid. Missing exact USNIC matches at 24, 48 and 72 hours still block joint historical verification. Wind, current, iceberg exposure and bathymetry are outside these SIC-only experiments.

## Reproduce

```sh
python -m scripts.evaluate_nrt_routes --archive data/archive --output /tmp/polaris-phase2
```

Each schedule writes a summary and a checksummed per-attempt case file. The case file records exact input age, release lag, endpoint SIC, primary and overlapping reasons, and per-layer connectivity. A spatially connected failure after endpoint validation is reported separately as a time-horizon failure.

- Archived schedule [summary](../data/evaluation/phase2/archived-midnight/nrt_route_metrics.json) and [cases](../data/evaluation/phase2/archived-midnight/nrt_route_cases.json)
- Release-aligned schedule [summary](../data/evaluation/phase2/training-release-aligned/nrt_route_metrics.json) and [cases](../data/evaluation/phase2/training-release-aligned/nrt_route_cases.json)
