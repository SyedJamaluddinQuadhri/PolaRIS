# Developer guide

Work from the repository root with Python 3.12 and Node 22.12+. Install the editable package and frontend lockfile dependencies as described in the [deployment guide](FINAL_DEPLOYMENT_GUIDE.md). Start the API with sh scripts/demo.sh after building the dashboard. For hot reload use npm --prefix frontend run dev, which proxies API traffic to port 8765.

Scientific code lives in polaris/, versioned experiments in configs/ and scripts/, results in data/evaluation/, Python tests in tests/, and live browser tests in frontend/tests/. Preserve issue-time availability, masks, vessel constraints and whole-member identities. Changes to a frozen experiment require a separately identified replication. Run the checks in [test report](FINAL_TEST_REPORT.md). Scientific CNN replay additionally requires the CPU PyTorch environment listed in the historical verification manifest.

For the full scientific suite on the tested Linux x86-64 platform install the archived CPU version before pytest:

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.10.0
pytest -q
python -m scripts.verify_integrated --output /tmp/polaris-science
```
