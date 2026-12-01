# Operational robustness for observation value

**SYNTHETIC / CONTROLLED SIMULATION**

Unavailable observation service, erasure, rejected provenance, invalid SIC or projected position, bad timestamp, delayed release, budget exhaustion and posterior mismatch are handled before evidence is upgraded. A forecast can arrive during the hold. The delivered observation uses the request-time member likelihood only if the release-time forecast carries the same member IDs. That alignment is a feature of the phase-specific simulator. The result does not authorize using unrelated forecast ensembles as if they were aligned. Mandatory waypoint guards remain active on a newly selected route. Tests inject a signaled estimator timeout. Live wall-clock cancellation, external service rejection protocols, and operational contradiction adjudication are unverified.

The additive GET `/validation/observations/{episode_id}/{policy}` returns the offline synthetic voyage, observation decision, candidate gross and net values, delay and cost, posterior effective sizes, evidence warnings and route when available, and aggregate study timing. Previous pre-departure VOI and sequential replay interfaces are preserved. Missing replay data return 503, unknown episodes 404 and unsupported policies 422.

## Reproduction

```sh
python -m scripts.evaluate_observation_acquisition development --output /tmp/phase7-replay
python -m scripts.evaluate_observation_acquisition heldout --output /tmp/phase7-replay
cmp /tmp/phase7-replay/development.json data/evaluation/scientific_validation/observation_acquisition/development.json
cmp /tmp/phase7-replay/results.json data/evaluation/scientific_validation/observation_acquisition/results.json
python -m scripts.evaluate_voi_ablation --output /tmp/phase7-legacy
pytest -q
ruff check .
mypy --explicit-package-bases --ignore-missing-imports polaris scripts/evaluate_observation_acquisition.py
```

Phase 8 can exercise integrated synthetic workflows for no-query, outage, and successful delivery with a paired no-acquisition control. Preregister a policy that explicitly values waiting for routine evidence in the sequential horizon before using the VOI estimator to choose acquisitions. Include an observation-service mock, end-to-end provenance checks, and completion and delay budgets. Retain all historical eligibility gates.
