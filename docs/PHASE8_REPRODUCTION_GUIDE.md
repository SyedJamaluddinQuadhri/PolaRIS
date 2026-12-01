# Reproduce Phase 8 offline

Use the repository root and an installed Python 3.12 scientific environment with the packages in pyproject.toml plus the historical verification dependencies recorded in data/evaluation/scientific_validation/forecast_verification/verification_manifest.json. The historical CNN needs PyTorch CPU. For the optional browser checks use the installed frontend lockfile dependencies and Chromium.

```sh
python -m scripts.verify_integrated --output /tmp/polaris-phase8-repeat
```

The command verifies frozen input digests, runs all eleven variants, compares the compressed voyage ledger and numerical summary with registered output digests, reruns the exact routing benchmark, profiles three ensemble sizes, runs the focused integration suite, replays the second vessel and reruns historical forecast verification. It writes the paired report, exact reference, per-family table, historical metrics and timings into the output directory. The comparison against the older pre-refinement Phase 5 routing archive prints False; the subsequent comparison checks every timing-independent field against the later Phase 4B reference. Historical metrics must match the archived file byte-for-byte. The claims matrix records the sources for prior-phase statements.

The Linux egress-blocked execution used the repository's existing seccomp filter:

```sh
python -c 'from scripts.verify_offline_demo import block_outbound; from scripts.verify_integrated import verify; from pathlib import Path; block_outbound(); verify(Path("/tmp/p8-release"))'
```

Other executed checks, with the repository virtual environment active:

```sh
pytest -q
ruff check .
mypy --explicit-package-bases --ignore-missing-imports polaris scripts/evaluate_integrated.py scripts/verify_integrated.py scripts/integrated_sensitivity.py scripts/benchmark_integrated.py
npm --prefix frontend run build
POLARIS_PORT=8784 python -m scripts.verify_offline_demo
# In a second terminal, while the server is running
POLARIS_URL=http://127.0.0.1:8784 POLARIS_CHROMIUM=/usr/bin/chromium npm --prefix frontend test
curl -fsS http://127.0.0.1:8784/validation/integrated/0/S5
pip check
npm --prefix frontend audit --offline --json
python -m scripts.evaluate_c2_controlled development --output /tmp/p8-c2
python -m scripts.evaluate_c2_controlled evaluation --output /tmp/p8-c2
cmp /tmp/p8-c2/results.json data/evaluation/scientific_validation/c2_controlled/results.json
```

The source baseline is a5bddd6, with evaluation design committed at f512d0c. The Phase 8 release commit contains the implementation, source hashes and archived outputs. Seed coordinates identify the family and replicate. Search times, process memory and browser duration vary by machine. [Input and result digests](../data/evaluation/scientific_validation/integrated/input_manifest.json)

The final egress-blocked replay verified 79 input digests, both primary output hashes, the exploratory vessel artifact and the historical metric file. Its focused suite passed 60 tests with one Starlette deprecation warning. The complete suite passed 194 tests with the Starlette warning and four pyproj warnings. Ruff passed; mypy reported no issues across 34 source files with its default untyped-body limitation. Python dependency consistency passed (pip disabled its unwritable cache). The offline npm audit listed zero advisories; current advisory database coverage was unverified. The browser logged a color-environment warning. Installed tool and library versions are recorded in [environment.json](../data/evaluation/scientific_validation/integrated/environment.json).
