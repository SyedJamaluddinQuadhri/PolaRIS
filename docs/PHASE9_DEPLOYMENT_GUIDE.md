# Local and server deployment

Requirements are Python 3.12, Node.js 22 and npm. Install pinned dependencies while online. Run from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
npm --prefix frontend ci
npm --prefix frontend run build
sh scripts/demo.sh
```

Open http://127.0.0.1:8765 in a browser on the same machine. Verify /health and /validation/integrated/22/S5. The bundle runs from packaged data. Linux users can rehearse with outbound sockets blocked using python -m scripts.verify_offline_demo. Use a different POLARIS_PORT if 8765 is in use.

| Configuration | Scope |
|---|---|
| POLARIS_HOST, POLARIS_PORT | Native launcher bind and port. Defaults to loopback and 8765. |
| POLARIS_PYTHON | Native launcher interpreter override. |
| POLARIS_DEV_BACKEND | Vite proxy origin for npm --prefix frontend run dev. Defaults to the local FastAPI service on port 8765. |
| VITE_API_BASE_URL | Optional build-time API base URL or same-origin prefix for JSON requests. It is public. This project uses a same-origin build. |
| POLARIS_SOURCE_BUNDLE | Optional server-controlled path to a reviewed, intentionally downloadable bundle. |

```sh
docker compose config -q
docker compose up --build -d
docker compose ps
curl -fsS http://127.0.0.1:8765/health
docker compose logs --tail=40 polaris
```

The Dockerfile builds the frontend and serves it from FastAPI in one container. It uses a non-root account, a health probe and a bounded concurrency setting. Compose binds loopback and sets CPU and memory limits. The managed Docker daemon ran out of layer-store space during this phase. Retry the commands on a Docker host with sufficient space and verify a cold image build and healthy startup.

For external hosting, use a reviewed single-instance container deployment or put both frontend and backend behind one HTTPS reverse proxy. The service keeps route IDs in process memory. Verify hard resource limits, host quotas, request deadlines, restart behavior and current advisories before sharing externally. An independently hosted static frontend requires a same-origin proxy or a deliberately configured CORS policy. No public host or DNS deployment was configured.

If the page returns 404, build frontend/dist and restart the launcher. If replay data return 503, check that data/evaluation/scientific_validation/integrated includes both summary.json and voyages.json.gz from the same checkpoint. Recompute a route if a saved local route ID expires.
