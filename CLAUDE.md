# CLAUDE.md — Dynamic Tracker Platform (Backend)

Guidance for any agent or developer working on this codebase. **This file
describes how *this* project is actually built — follow these conventions, not
generic templates.** When in doubt, copy the structure of an existing module.

---

## 1. What this is

A backend API for a personal **tracking platform**: users create trackers (from
templates or custom), define dynamic typed fields, log entries, set goals and
reminders, view analytics, build dashboards from widgets, and earn streaks.

### Stack (do not swap these out without a reason)

| Concern | Choice |
|---|---|
| Web framework | FastAPI (async) |
| Validation / settings | Pydantic v2 + pydantic-settings |
| ORM | SQLAlchemy 2.0 (typed `Mapped[...]`), **async**, `asyncpg` |
| Migrations | Alembic (async env) |
| DB | PostgreSQL 16 |
| Cache / rate-limit / scheduling anchor | Redis 7 |
| Logging | structlog |
| Auth | JWT access + refresh (rotation), RBAC |
| Packaging | `pip` + `requirements.txt` (NOT uv/poetry) |
| Lint / types | ruff + mypy (config in `pyproject.toml`) |
| Container | Docker + Docker Compose |

> ❗ There is **no** SQLModel, Celery, MinIO, `uv`, or AI microservice here. If a
> doc or skill tells you to use those, it's not describing this project.

---

## 2. Architecture — modular monolith

Cross-cutting infrastructure lives in top-level packages; every feature lives in
its own self-contained module under `app/modules/<name>/`.

```
app/
├── core/            # config (Settings), logging (structlog), redis client factory
├── database/        # Base + mixins, async engine/session, shared enums, model registry, column types
├── middleware/      # request_id, logging, rate_limit (Redis), security_headers
├── dependencies/    # FastAPI deps: get_db, get_redis, pagination_params
├── shared/          # APIModel, Page[T], domain exceptions + handlers, BaseRepository, health router
├── modules/         # feature modules (see §4)
├── router.py        # mounts every module router under /api/v1
└── main.py          # app factory + lifespan (Redis pool, engine dispose)

alembic/versions/    # migration chain (see §6)
scripts/             # dispatch_reminders.py (worker), smoke_test.py (e2e + seed)
tests/               # pytest (async); pure-logic unit tests + httpx integration tests
```

### Layering rule (strict)

```
routes  →  service  →  repository  →  ORM model
  │           │            │
  │           │            └─ all SQL lives here (selects, joins, aggregates)
  │           └─ business logic; OWNS the transaction (commit/rollback); raises domain errors
  └─ thin: parse request, call one service method, return a response schema
```

- **Routes never touch the DB session directly** beyond passing it into a service.
- **Services never import FastAPI** (no `HTTPException`, no `Request`). They raise
  domain exceptions from `app/shared/exceptions.py`; the global handlers turn
  those into HTTP responses.
- **Repositories never commit.** Only services commit.

---

## 3. Core conventions

### Schemas (Pydantic v2)
- All API schemas subclass `APIModel` (`app/shared/schemas.py`): `from_attributes=True`,
  `extra="forbid"`, `populate_by_name=True`, whitespace-stripped.
- Paginated lists return `Page[T]` (`items`, `total`, `page`, `size`).
- Return the response model **as the function return type**, not as a decorator
  arg, unless you need to filter fields.
- Trivial acks return `MessageResponse`.

### Dependencies — use the shared ones
- `get_db` → `AsyncSession` (one session per request; rolls back on exception).
- `get_redis` → shared `Redis` from the pool created in `lifespan`.
- `pagination_params` → `PaginationParams(page, size)` with `.offset` / `.limit`.
- Auth: `get_current_user`, `require_role(*roles)`, `require_admin` from
  `app.modules.auth.dependencies`.

### Repositories
- Generic CRUD base: `class XRepository(BaseRepository[X]): model = X`.
- Add domain queries as methods (e.g. `get_owned`, `list_for_user`).

### Ownership & authorization
- Every user-owned resource is **owner-scoped**: queries filter by `user_id`
  (directly, or by joining through the parent tracker).
- Accessing another user's resource returns **404, not 403** — we don't reveal
  that the resource exists. (RBAC `require_admin` is used for global resources
  like template categories / templates.)

### Errors
Raise these (from `app/shared/exceptions.py`), never `HTTPException`:

| Exception | HTTP | use for |
|---|---|---|
| `NotFoundError` | 404 | missing / not-owned resource |
| `ConflictError` | 409 | uniqueness / state conflict |
| `ValidationError` | 422 | semantic validation beyond Pydantic |
| `AuthenticationError` | 401 | bad/missing credentials or token |
| `AuthorizationError` | 403 | authenticated but not allowed |

They carry `message` + optional `details` dict and are serialized as
`{"error": {"code", "message", "details?}}`. `IntegrityError`, `SQLAlchemyError`,
request-validation, and unhandled exceptions also have handlers — registered in
`register_exception_handlers(app)`.

### Async
- All I/O path operations are `async def`; all DB calls are `await`ed.
- Pure computation (period math, streak math, validation engine) lives in
  **sync, dependency-free** helper modules so it's unit-testable without a DB.

---

## 4. Anatomy of a module

A typical module (`app/modules/<name>/`):

| File | Responsibility |
|---|---|
| `models.py` | SQLAlchemy ORM model(s) + any module-local enum |
| `repositories.py` | data access (`BaseRepository` subclass + query methods) |
| `services.py` | business logic; owns transactions; raises domain errors |
| `schemas.py` | Pydantic request/response models (`APIModel` subclasses) |
| `routes.py` | FastAPI `APIRouter` named `router`; thin handlers |
| `__init__.py` | export public symbols — **see the import-cycle warning in §8** |

Some modules add a focused extra file for the "engine" part:
- `entries/validation.py` — reusable, ORM-light entry-value validation engine.
- `goals/periods.py`, `analytics/range.py` — pure date/bucket math.
- `reminders/scheduler.py` — pure next-fire computation.
- `reminders/channels.py` — `NotificationChannel` Protocol + default impl (push-ready seam).
- `streaks/engine.py`, `streaks/badges.py` — pure streak math + badge registry.
- `widgets/widget_types.py` — widget-type **registry** (add a type without a migration).

### Current modules
`auth`, `users` (also owns **settings**), `tracker_categories`, `templates`,
`trackers`, `entries`, `goals`, `reminders`, `favorites`, `widgets`, `streaks`,
`analytics`.

---

## 5. Database conventions

- **PK:** `UUIDPrimaryKeyMixin` — UUIDv4 minted in Python (`default=uuid.uuid4`).
- **Timestamps:** `TimestampMixin` (`created_at`, `updated_at`, tz-aware, server defaults).
  Only add it when the table needs `updated_at`; some spec tables intentionally
  have just `created_at`.
- **Constraint naming:** enforced by `NAMING_CONVENTION` on `Base.metadata`
  (`app/database/base.py`). Use the same `fk_`/`uq_`/`ix_`/`pk_` names in migrations.
- **Enums:** Postgres native enums. Always pass
  `values_callable=lambda e: [m.value for m in e]` so the **values** (`"user"`),
  not member names (`"USER"`), are persisted. Shared `FieldType` lives in
  `app/database/enums.py` (9 values); module-specific enums live in that module's
  `models.py`.
- **JSONB** for schemaless payloads (`options_json`, widget `configuration_json`).
- **Times are UTC.** Goals, reminders, streaks, analytics all bucket on UTC days.
  Per-user timezone is stored on `users.timezone` but **not yet wired** into
  scheduling — keep that in mind before "fixing" a timezone calculation.
- **Dynamic entry values** use a **typed-column EAV** layout: `tracker_entry_values`
  has one row per field with exactly one of `value_text / value_number /
  value_boolean / value_date / value_time` populated, chosen by field type.

---

## 6. Migrations

Chain (each `down_revision` points at the previous):

```
0001 initial — users, refresh_tokens (+ user_role enum)
0002 templates, template_categories, trackers, tracker_fields (+ field_type enum)
0003 add tracker_fields.unit
0004 tracker_entries, tracker_entry_values
0005 goals (+ goal_period_type, goal_aggregation enums)
0006 reminders (+ reminder_repeat_type enum)
0007 favorite_trackers
0008 dashboard_widgets
0009 tracker_streaks
0010 user profile columns + user_preferences (+ theme_type enum)
```

Rules:
- **Every model must be imported in `app/database/models.py`** or Alembic
  autogenerate won't see it (and `alembic/env.py` imports that module).
- Migrations are **hand-written** here (clear, explicit), following the existing
  files. For enums: create the type with `checkfirst=True`, then reference it in
  columns with `postgresql.ENUM(..., create_type=False)`; drop it in `downgrade`.
- Migrations apply automatically on container start via `entrypoint.sh`
  (`alembic upgrade head`), unless `RUN_MIGRATIONS=false`.
- Manual: `alembic upgrade head` / `alembic downgrade -1`. The DB URL is injected
  from `Settings` in `alembic/env.py` (don't put it in `alembic.ini`).

---

## 7. Adding a new module — checklist

1. `app/modules/<name>/models.py` — ORM model(s) + enum(s). Add FKs with explicit
   `ondelete` (`CASCADE` for owned children, `SET NULL` for soft references).
2. Register the model(s) in **`app/database/models.py`** (`__all__` + import).
3. `repositories.py` — `BaseRepository` subclass + `get_owned`/`list_*` queries.
4. `schemas.py` — `APIModel` create/update/out; use `Page[T]` for lists.
5. `services.py` — business logic; validate ownership; `await self.session.commit()`.
6. `routes.py` — `router = APIRouter()`; thin handlers; `Depends(get_current_user)`.
7. Mount in **`app/router.py`** (give it a `prefix` + `tags`, or declare full
   paths in the routes if it nests under another resource, e.g. entries/goals/streaks).
8. Write the Alembic migration (next number, `down_revision` = current head).
9. Tests in `tests/`: pure-logic unit tests + an httpx integration test.
10. Run the import-graph + boot check (see §9) before claiming it works.

---

## 8. Module `__init__.py` & the import-cycle trap

Most modules re-export `router` from `__init__.py`. **`users` does not** — and
must not. `users` is imported very early (auth schemas reference
`users.models.Role`); if `users/__init__.py` imports `users.routes`, it pulls in
`auth.dependencies` while `auth` is still initializing → circular import crash at
startup. The router is imported directly in `app/router.py` instead.

Rule of thumb: a module that is imported by `auth` (or by `app/database/models.py`
very early) should keep its `__init__.py` to models/repositories only.

---

## 9. Verifying changes

Compile-checking is **not enough** — it misses import cycles, SQLAlchemy mapper
errors, and Pydantic schema build errors. Always do a real import + app build:

```bash
# from the project root, with env vars set (or a .env present)
python -c "
import app.database.models
from sqlalchemy.orm import configure_mappers; configure_mappers()
from app.main import create_app; create_app()
print('boot OK')
"
```

Then the full end-to-end check against a running stack:

```bash
docker compose up --build -d        # applies migrations, starts api+db+redis
python -m scripts.smoke_test        # registers a user and exercises every module
pytest                              # unit + integration tests
```

---

## 10. Gotchas already hit (don't re-introduce)

- **`cors_origins` env parsing:** it's a `list[str]`, so pydantic-settings tries
  `json.loads` on the env value *before* validators. The field is annotated
  `Annotated[list[str], NoDecode]` so a comma-separated `CORS_ORIGINS` is accepted
  and split by the validator. Keep `NoDecode` on any list/dict settings field fed
  from a plain-string env var.
- **structlog `add_logger_name`:** we use `PrintLoggerFactory` (no stdlib `.name`),
  so that processor is omitted; `get_logger(name)` binds `logger=name` itself.
  Don't re-add `add_logger_name` without switching the logger factory.
- **`select` field type:** custom trackers expose `select`, but it's stored as the
  shared `FieldType.SINGLE_CHOICE` (the 9-value enum is canonical). The entry
  validation engine and analytics treat `single_choice` accordingly.
- **Streak hooks:** `entries.services` calls `StreakService.register_entry` on
  create and `recalculate` on delete, **in the same transaction** (the streak
  service does not commit on its own). Don't make those hooks commit.
- **`.env` is required** for Docker (compose reads `${POSTGRES_*}` and `env_file`).
  It's git-ignored; copy `.env.example` → `.env` and set a real `SECRET_KEY`.

---

## 11. Auth & RBAC quick reference

```python
from fastapi import Depends
from app.modules.auth.dependencies import get_current_user, require_admin, require_role
from app.modules.users.models import Role, User

# any authenticated user
async def handler(user: User = Depends(get_current_user)): ...

# admin only
@router.post("/x", dependencies=[Depends(require_admin)])

# specific roles
@router.post("/y", dependencies=[Depends(require_role(Role.ADMIN, Role.USER))])
```

- Access JWT carries `sub` (user id) + `role`; refresh tokens are stored hashed by
  `jti` so logout = revoke. Refresh rotates (single-use). Changing the password
  revokes all refresh tokens.

---

## 12. Definition of done (per change)

- [ ] Layering respected (route → service → repo); service owns the commit.
- [ ] Domain exceptions, not `HTTPException`; owner-scoped (404 on foreign access).
- [ ] Model registered in `app/database/models.py`; migration written + chained.
- [ ] `Annotated`/typed schemas; `response_model` as return type; OpenAPI summaries.
- [ ] Boots clean (§9 import+build); tests added and passing.
- [ ] No secrets in code; structured logging (no `print`).
```
