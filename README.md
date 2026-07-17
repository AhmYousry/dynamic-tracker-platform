# Dynamic Tracker Platform — Backend API

Production-ready backend for a flexible personal-tracking platform. Users
create trackers from templates or build custom ones with dynamic fields, log
entries, configure goals/reminders, view analytics, build custom dashboards,
and track streaks.

## Stack

| Layer        | Choice                                      |
|--------------|---------------------------------------------|
| Web          | FastAPI + Uvicorn                           |
| Validation   | Pydantic v2 / pydantic-settings             |
| Database     | PostgreSQL 16, async SQLAlchemy 2.0, asyncpg|
| Migrations   | Alembic (async)                             |
| Cache/queue  | Redis 7                                     |
| Container    | Docker + Docker Compose                     |
| Logging      | structlog                                   |
| Auth         | JWT (access + refresh) — added next phase   |

## Architecture

Modular monolith — each feature lives under `app/modules/<name>/` with its
own `models.py`, `repositories.py`, `services.py`, `schemas.py`, `routes.py`.
Cross-cutting concerns live in `app/core`, `app/database`, `app/middleware`,
`app/dependencies`, and `app/shared`.

```
app/
├── core/          # config, logging, redis client
├── database/      # base, async session, mixins, types, model registry
├── middleware/    # request id, logging, rate limit, security headers
├── dependencies/  # FastAPI deps: db session, redis, pagination
├── shared/        # base schemas, repository, exceptions, health
├── modules/       # feature modules (auth, users, trackers, ...)
├── router.py      # v1 router aggregation
└── main.py        # FastAPI app factory + lifespan
```

## Quick start

```bash
# 1. Configure environment
cp .env.example .env
# Edit SECRET_KEY (run: python -c "import secrets; print(secrets.token_urlsafe(64))")

# 2. Start everything
docker compose up --build

# 3. Verify
curl http://localhost:8000/health
curl http://localhost:8000/health/ready
# OpenAPI docs: http://localhost:8000/docs
```

## Local development (without Docker)

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt

# Bring up dependencies only
docker compose up -d postgres redis

# Run migrations
alembic upgrade head

# Run the API with reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Endpoints (phase 1)

| Method | Path             | Purpose                                |
|--------|------------------|----------------------------------------|
| GET    | `/health`        | Liveness — process is up               |
| GET    | `/health/live`   | Alias of `/health` for orchestrators   |
| GET    | `/health/ready`  | Readiness — checks Postgres + Redis    |
| GET    | `/docs`          | Swagger UI (non-production only)       |
| GET    | `/redoc`         | ReDoc (non-production only)            |

Feature endpoints (`/api/v1/*`) come online as their modules ship.

## Tests

```bash
pytest
```

## Migrations

```bash
# After adding ORM models — autogenerate the migration
alembic revision --autogenerate -m "describe the change"

# Apply
alembic upgrade head

# Roll back one revision
alembic downgrade -1
```

## Roadmap

- **Phase 2** — auth + users
- **Phase 3** — tracker_categories, templates, trackers, entries
- **Phase 4** — goals, reminders, streaks, favorites
- **Phase 5** — analytics, dashboard, widgets
