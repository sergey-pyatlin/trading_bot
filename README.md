# Trading Bot

Sandbox-first algorithmic trading platform. The architecture and stage gates are defined in
[`ARCHITECTURE.md`](ARCHITECTURE.md) and [`DEVELOPMENT_PLAN.md`](DEVELOPMENT_PLAN.md).

## Requirements

- Python 3.11 or newer
- Docker Engine with Docker Compose v2 for PostgreSQL and Redis
- Copy `.env.example` to `.env` and replace local-only secret values

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install uv==0.14.0
uv sync --locked --extra dev
Copy-Item .env.example .env
```

Set `DATABASE_URL` in `.env` to the Compose hostname `postgres` when Django runs in a container.
For host-based Django processes use `localhost` as the PostgreSQL and Redis hostname.

```powershell
docker compose up --build -d postgres redis
docker compose --profile tools run --rm migrate
docker compose up --build -d web celery-worker celery-beat
```

- Liveness: <http://localhost:8000/health/live/>
- Readiness: <http://localhost:8000/health/ready/>
- API v1 entry point: <http://localhost:8000/api/v1/>
- Django Admin: <http://localhost:8000/admin/>

The API root is only a versioned skeleton. Trading resources and order-control endpoints are not
implemented in this stage. No exchange connection or live order submission is configured.

## Checks

```powershell
uv run --locked --extra dev pytest
uv run --locked --extra dev ruff check .
uv run --locked --extra dev mypy config manage.py
```

Database migrations are run as a separate one-shot Compose service, never in the trading event loop.
Do not apply migrations to a production database without explicit approval.
