"""Streak service — calculation engine + read access.

Two ways the streak changes:
- `register_entry(...)`  — fast incremental update, called when an entry is
  added on a given date.
- `recalculate(...)`     — full recompute from all entry dates, called when
  data changes out of order (entry deleted, back-dated edit, etc.).

Both operate on the injected session and **do not commit** — the caller owns
the transaction (so streak updates are atomic with the entry write that
triggered them). Read methods that need to lazily initialize a row commit
themselves.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.streaks.badges import EarnedBadge, evaluate_badges
from app.modules.streaks.engine import (
    compute_streaks,
    effective_current_streak,
)
from app.modules.streaks.models import TrackerStreak
from app.modules.streaks.repositories import StreakRepository
from app.modules.trackers.repositories import TrackerRepository
from app.shared.exceptions import NotFoundError


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


class StreakService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = StreakRepository(session)
        self.trackers = TrackerRepository(session)

    # ── Mutation hooks (no commit — caller owns the transaction) ──────────

    async def register_entry(self, tracker_id: uuid.UUID, *, entry_date: date) -> None:
        """Incrementally fold a newly-added entry date into the streak."""
        streak = await self.repo.get_or_create(tracker_id)
        last = streak.last_entry_date

        if last is None:
            streak.current_streak = 1
            streak.longest_streak = max(streak.longest_streak, 1)
            streak.last_entry_date = entry_date
        elif entry_date == last:
            return  # same day already counted
        elif entry_date == last + timedelta(days=1):
            streak.current_streak += 1
            streak.longest_streak = max(streak.longest_streak, streak.current_streak)
            streak.last_entry_date = entry_date
        elif entry_date > last:
            # A gap was skipped → start a new run.
            streak.current_streak = 1
            streak.last_entry_date = entry_date
        else:
            # Back-dated entry — the incremental model can't reason about it,
            # so fall back to an authoritative recompute.
            await self._recompute(tracker_id, streak)
        await self.session.flush()

    async def recalculate(self, tracker_id: uuid.UUID) -> TrackerStreak:
        """Authoritative recompute from all entry dates (no commit)."""
        streak = await self.repo.get_or_create(tracker_id)
        await self._recompute(tracker_id, streak)
        await self.session.flush()
        return streak

    # ── Reads ─────────────────────────────────────────────────────────────

    async def get(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> TrackerStreak:
        await self._assert_owned(tracker_id, user_id=user_id)
        streak = await self.repo.get_by_tracker(tracker_id)
        if streak is None:
            # Lazily initialize on first read.
            streak = await self.recalculate(tracker_id)
            await self.session.commit()
            await self.session.refresh(streak)
        return streak

    async def force_recalculate(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> TrackerStreak:
        await self._assert_owned(tracker_id, user_id=user_id)
        streak = await self.recalculate(tracker_id)
        await self.session.commit()
        await self.session.refresh(streak)
        return streak

    async def badges(
        self, tracker_id: uuid.UUID, *, user_id: uuid.UUID
    ) -> list[EarnedBadge]:
        streak = await self.get(tracker_id, user_id=user_id)
        return evaluate_badges(
            current_streak=streak.current_streak,
            longest_streak=streak.longest_streak,
        )

    @staticmethod
    def active_streak(streak: TrackerStreak, *, today: date | None = None) -> int:
        return effective_current_streak(
            current_streak=streak.current_streak,
            last_entry_date=streak.last_entry_date,
            today=today or _utc_today(),
        )

    @staticmethod
    def is_active(streak: TrackerStreak, *, today: date | None = None) -> bool:
        return StreakService.active_streak(streak, today=today) > 0

    # ── Internals ─────────────────────────────────────────────────────────

    async def _recompute(self, tracker_id: uuid.UUID, streak: TrackerStreak) -> None:
        dates = await self.repo.entry_dates(tracker_id)
        result = compute_streaks(dates)
        streak.current_streak = result.current_streak
        # longest never decreases below a previously recorded peak.
        streak.longest_streak = max(streak.longest_streak, result.longest_streak)
        streak.last_entry_date = result.last_entry_date

    async def _assert_owned(self, tracker_id: uuid.UUID, *, user_id: uuid.UUID) -> None:
        if await self.trackers.get_owned(tracker_id, user_id=user_id) is None:
            raise NotFoundError("Tracker not found.")
