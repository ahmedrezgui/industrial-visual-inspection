# Development guide

## Setup

Install Python 3.12 and Node.js 22.18.0 with npm. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if needed, for example with `python -m pip install uv==0.14.0` in a tools environment on your PATH. Check `uv --version` and `node --version` before following the [startup commands](../README.md#try-it-locally). In Windows PowerShell, use `npm.cmd` if script execution policy blocks `npm.ps1`.

The root `pyproject.toml` defines the installable Python package and development group. `uv sync --locked` creates the project environment from `uv.lock`. Run `npm ci` inside `dashboard/` to reproduce the dependency tree in `package-lock.json`. The initial install needs access to the package registries.

## Health contract

The FastAPI application factory reads the optional `INSPECTION_ENVIRONMENT` variable at startup. Allowed values are `development` (default), `test` and `production`. This is a reporting label. Invalid values fail startup. Changing the label does not configure hosting or access controls.

Visit the [interactive API docs](http://127.0.0.1:8000/api/docs) or make a request from a terminal.

```sh
curl http://127.0.0.1:8000/api/v1/health
```

The default service returns HTTP 200 with `Cache-Control: no-store`. The version comes from the installed Python distribution.

```json
{"status":"ok","version":"0.1.0","environment":"development"}
```

Unknown routes and unsupported methods return HTTP 404 and 405 respectively with a numeric `status` and string `message`. For example, a request to `/api/v1/missing` returns `{"status":404,"message":"Not Found"}`.

The dashboard polls every 30 seconds and times out after 5 seconds. To verify recovery, stop the API, open the service status menu and select **Check again**. Restart the API and retry. If the direct health URL works but the dashboard still reports an error, check the proxy target in `dashboard/vite.config.ts`. By default Vite targets localhost on port 8000. Set `API_URL` before starting Vite to change the target.

## Checks

Run from the repository root after installing both dependency sets.

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv build --wheel
npm --prefix dashboard run lint
npm --prefix dashboard run typecheck
npm --prefix dashboard test
npm --prefix dashboard run build
```

Install the Git hook with `uv run --locked pre-commit install`. Run it on the whole repository with `uv run --locked pre-commit run --all-files`. Its first run installs an isolated Ruff environment. The dashboard hook uses the local npm installation.

[GitHub Actions](../.github/workflows/ci.yml) runs separate Python and dashboard jobs on pushes and pull requests. The dashboard job also builds Docker Compose and runs the synthetic workflow in Chrome. Backend tests exercise the app in process, and frontend tests use simulated HTTP responses and small file fixtures. To check the compiled UI against a running API, run `npm --prefix dashboard run preview -- --host 127.0.0.1` after the build and visit [the local preview](http://127.0.0.1:4173). Vite preview is for local verification.
