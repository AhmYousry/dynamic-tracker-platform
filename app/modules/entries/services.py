"""Entry service — create/edit/delete/get/list, all owner-scoped.

Value validation is delegated to the reusable validation engine, which checks
submitted values against the tracker's current field definitions.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.entries.models import TrackerEntry, TrackerEntryValue
from app.modules.entries.repositories import TrackerEntryRepository
from app.modules.entries.schemas import (
    EntryCreate,
    EntryUpdate,
    EntryValueInput,
    EntryValueOut,
)
from app.modules.entries.validation import extract_value, validate_entry_values
from app.modules.streaks.services import StreakService
from app.modules.trackers.models import TrackerField
from app.modules.trackers.repositories import TrackerRepository
from app.shared.exceptions import NotFoundError


class EntryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = TrackerEntryRepository(session)
        self.trackers = TrackerRepository(session)
        # Streak updates share this session, so they commit atomically with the
        # entry write that triggers them.
        self.streaks = StreakService(session)

    # ── Reads ─────────────────────────────────────────────────────────────

    async def get(self, entry_id: uuid.UUID, *, user_id: uuid.UUID) -> TrackerEntry:
        entry = await self.repo.get_owned(entry_id, user_id=user_id)
        if entry is None:
            raise NotFoundError("Entry not found.")
        return entry

    async def list(
        self,
        *,
        tracker_id: uuid.UUID,
        user_id: uuid.UUID,
        sort: str | None = None,
        offset: int,
        limit: int,
    ) -> tuple[list[TrackerEntry], int]:
        # Ensure the tracker exists and belongs to the user (404 otherwise).
        await self._get_tracker_fields(tracker_id, user_id=user_id)
        return await self.repo.list_for_tracker(
            tracker_id=tracker_id,
            user_id=user_id,
            sort=sort,
            offset=offset,
            limit=limit,
        )

    # ── Create / edit / delete ────────────────────────────────────────────

    async def create(
        self,
        tracker_id: uuid.UUID,
        payload: EntryCreate,
        *,
        user_id: uuid.UUID,
    ) -> TrackerEntry:
        fields = await self._get_tracker_fields(tracker_id, user_id=user_id)
        column_kwargs = validate_entry_values(fields, _to_map(payload.values))

        entry = TrackerEntry(tracker_id=tracker_id, user_id=user_id)
        entry.values = [
            TrackerEntryValue(field_id=field_id, **kwargs)
            for field_id, kwargs in column_kwargs.items()
        ]
        self.session.add(entry)
        await self.session.flush()

        # Update the streak in the same transaction. The entry's date is "now"
        # (matches its server-side created_at), so we don't need to refresh it.
        await self.streaks.register_entry(
            tracker_id, entry_date=datetime.now(timezone.utc).date()
        )

        await self.session.commit()
        await self.session.refresh(entry, attribute_names=["values"])
        return entry

    async def update(
        self,
        entry_id: uuid.UUID,
        payload: EntryUpdate,
        *,
        user_id: uuid.UUID,
    ) -> TrackerEntry:
        entry = await self.get(entry_id, user_id=user_id)
        fields = await self._get_tracker_fields(entry.tracker_id, user_id=user_id)
        column_kwargs = validate_entry_values(fields, _to_map(payload.values))

        # Replace the full value set; delete-orphan removes the old rows.
        entry.values = [
            TrackerEntryValue(field_id=field_id, **kwargs)
            for field_id, kwargs in column_kwargs.items()
        ]
        await self.session.commit()
        await self.session.refresh(entry, attribute_names=["values"])
        return entry

    async def delete(self, entry_id: uuid.UUID, *, user_id: uuid.UUID) -> None:
        entry = await self.get(entry_id, user_id=user_id)
        tracker_id = entry.tracker_id
        await self.repo.delete(entry)
        await self.session.flush()
        # Deleting an entry can break a run — recompute authoritatively.
        await self.streaks.recalculate(tracker_id)
        await self.session.commit()

    # ── Serialization helper ──────────────────────────────────────────────

    async def serialize(self, entry: TrackerEntry) -> list[EntryValueOut]:
        """Turn stored value rows back into typed API values.

        Needs the field definitions to know which `value_*` column to read and
        what type to present.
        """
        fields = await self._get_tracker_fields(
            entry.tracker_id, user_id=entry.user_id
        )
        fields_by_id = {f.id: f for f in fields}

        out: list[EntryValueOut] = []
        for row in entry.values:
            field = fields_by_id.get(row.field_id)
            if field is None:
                # Field was deleted after the value was written — skip defensively.
                continue
            out.append(
                EntryValueOut(
                    field_id=field.id,
                    field_name=field.field_name,
                    field_type=field.field_type,
                    value=extract_value(field.field_type, row),
                )
            )
        return out

    # ── Internals ─────────────────────────────────────────────────────────

    async def _get_tracker_fields(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> list[TrackerField]:
        tracker = await self.trackers.get_owned(tracker_id, user_id=user_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        return list(tracker.fields)


def _to_map(values: list[EntryValueInput]) -> dict[uuid.UUID, Any]:
    return {v.field_id: v.value for v in values}
