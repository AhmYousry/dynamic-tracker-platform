# Dynamic Tracker Platform

Production-ready backend API for a flexible personal-tracking platform.

Users create trackers from templates or build custom ones with dynamic fields, log entries, set goals and reminders, view analytics, build dashboards from widgets, and track streaks.

## Stack

| Layer        | Choice                                       |
|--------------|----------------------------------------------|
| Web          | FastAPI + Uvicorn                            |
| Validation   | Pydantic v2 / pydantic-settings              |
| Database     | PostgreSQL 16, async SQLAlchemy 2.0, asyncpg |
| Migrations   | Alembic (async)                              |
| Cache        | Redis 7                                      |
| Auth         | JWT (access + refresh tokens)                |
| Container    | Docker + Docker Compose                      |
| Logging      | structlog                                    |
| Testing      | pytest + pytest-asyncio                      |
| Linting      | ruff + mypy (strict)                         |

## Architecture

Modular monolith. Each feature lives under `app/modules/<name>/` with its own `models.py`, `repositories.py`, `services.py`, `schemas.py`, and `routes.py`.

```
app/
├── core/            # config, logging, redis client, openapi metadata
├── database/        # async session, base model, types, enums
├── middleware/      # request id, structured logging, rate limiting, security headers
├── dependencies/    # FastAPI deps: db session, redis, pagination
├── shared/          # base schemas, generic repository, exceptions, health probes
├── modules/         # feature modules (see below)
├── router.py        # v1 router aggregation
└── main.py          # app factory + lifespan
```

## Features

| Module                | Description                                         |
|-----------------------|-----------------------------------------------------|
| `auth`                | Registration, login, token refresh, logout           |
| `users`               | Profile, credentials, theme, notifications, prefs    |
| `tracker_categories`  | Template taxonomy (admin-managed)                    |
| `templates`           | Browse and clone tracker templates                   |
| `trackers`            | Custom trackers: CRUD, archive, search, sort         |
| `entries`             | Typed, validated entry values per tracker            |
| `goals`               | Targets with progress tracking and statistics        |
| `reminders`           | Scheduled reminders (daily / weekly / monthly)       |
| `favorites`           | Favorite trackers                                    |
| `streaks`             | Consecutive-day streaks and achievement badges       |
| `analytics`           | Field-type-aware analytics and trend data            |
| `widgets`             | Composable dashboard widgets                         |

## API Reference

All feature endpoints live under `/api/v1`. Swagger UI and ReDoc are available in non-production environments.

### Authentication

Bearer JWT. Obtain tokens via `POST /api/v1/auth/login`, then pass the access token as `Authorization: Bearer <token>`.

| Method | Path                        | Description                                |
|--------|-----------------------------|--------------------------------------------|
| POST   | `/api/v1/auth/register`     | Create a new account                       |
| POST   | `/api/v1/auth/login`        | Get access + refresh token pair            |
| POST   | `/api/v1/auth/refresh`      | Rotate refresh token for a new pair        |
| POST   | `/api/v1/auth/logout`       | Revoke a refresh token                     |
| POST   | `/api/v1/auth/logout-all`   | Revoke all active sessions                 |
| GET    | `/api/v1/auth/me`           | Return the authenticated user              |

### Health

| Method | Path             | Description                                |
|--------|------------------|--------------------------------------------|
| GET    | `/health`        | Liveness — process is up                   |
| GET    | `/health/live`   | Alias for orchestrators                    |
| GET    | `/health/ready`  | Readiness — checks Postgres + Redis        |

### Conventions

- **Errors:** `{"error": {"code", "message", "details?"}}`
- **Lists:** paginated via `Page` envelope (`items`, `total`, `page`, `size`, `pages`, `has_next`, `has_prev`)
- **Sorting:** `?sort=field` or `?sort=-field` (descending), comma-separated for multiple
- **Tracing:** every response carries an `X-Request-ID` header

## Getting Started

### Docker (recommended)

```bash
cp .env.example .env
# edit .env — generate SECRET_KEY:
#   python -c "import secrets; print(secrets.token_urlsafe(64))"

docker compose up --build
```

API runs at `http://localhost:8000`. Docs at `http://localhost:8000/docs`.

### Local Development

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux

pip install -r requirements.txt

# start only Postgres + Redis
docker compose up -d postgres redis

# apply migrations
alembic upgrade head

# run with hot reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Environment Variables

Copy `.env.example` to `.env` and fill in the values. Key variables:

| Variable             | Description                          | Default                        |
|----------------------|--------------------------------------|--------------------------------|
| `SECRET_KEY`         | JWT signing key (64+ chars)          | **required**                   |
| `POSTGRES_HOST`      | Database host                        | `postgres` (Docker) / `localhost` |
| `POSTGRES_PASSWORD`  | Database password                    | **required**                   |
| `REDIS_HOST`         | Redis host                           | `redis` (Docker) / `localhost` |
| `CORS_ORIGINS`       | Comma-separated allowed origins      | `http://localhost:3000`        |
| `RATE_LIMIT_PER_MINUTE` | Requests per minute per IP        | `120`                          |

Full list in `.env.example`.

## Testing

```bash
pytest
```

## Database Migrations

```bash
# autogenerate after model changes
alembic revision --autogenerate -m "describe the change"

# apply
alembic upgrade head

# rollback one revision
alembic downgrade -1
```

## License

Proprietary.
