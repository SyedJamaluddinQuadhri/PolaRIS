# Install and run the release

Extract the release to a writable folder. From its root, prepare the local environment while connected:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
npm --prefix frontend ci
npm --prefix frontend run build
sh scripts/demo.sh
```

Open http://127.0.0.1:8765 on the same computer and verify /health. No environmental downloads occur at startup. For Linux offline verification use python -m scripts.verify_offline_demo. Browser testing uses a separately installed Chromium with POLARIS_CHROMIUM set to its executable.

Docker hosts can use docker compose up --build -d followed by docker compose ps. Confirm health and replay episode 22 before the event. Public hosting requires a selected host, HTTPS ingress, resource limits and review of session isolation. [Configuration and troubleshooting](PHASE9_DEPLOYMENT_GUIDE.md)
