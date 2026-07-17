#!/usr/bin/env bash
set -euo pipefail

# Auto-run migrations on startup unless explicitly disabled.
# Disable in deployment environments where migrations are managed separately
# (e.g., by a one-shot job in CI/CD).
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "[entrypoint] Applying database migrations..."
    alembic upgrade head
fi

echo "[entrypoint] Starting: $*"
exec "$@"
