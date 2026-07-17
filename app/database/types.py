"""Reusable column type aliases for ORM models.

Use these via `Annotated[...]` in mapped column definitions to keep models
readable and consistent (e.g. tz-aware timestamps everywhere, JSONB by default).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import mapped_column

# Timezone-aware UTC datetime — the only timestamp type used in this codebase.
TZDateTime = Annotated[datetime, mapped_column(DateTime(timezone=True))]

# Variable-length text with a hard cap — preferred over unbounded TEXT for
# fields that have a natural upper bound (names, slugs, titles).
Str255 = Annotated[str, mapped_column(String(255))]
Str1024 = Annotated[str, mapped_column(String(1024))]

# JSONB for schemaless payloads (dynamic field values, widget configs, etc.).
JsonB = Annotated[dict, mapped_column(JSONB)]
