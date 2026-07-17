"""Achievement / badge registry.

Badges are computed (not stored) from streak stats, so adding a new badge is a
one-line registry change — no migration, no persistence. Each badge declares
which metric it watches (`longest` for permanent achievements, `current` for
"keep it going" badges) and the threshold to earn it.

To add a badge: append a `BadgeDefinition` to `BADGES`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

BadgeMetric = Literal["current", "longest"]


@dataclass(frozen=True, slots=True)
class BadgeDefinition:
    code: str
    label: str
    description: str
    metric: BadgeMetric
    threshold: int


BADGES: tuple[BadgeDefinition, ...] = (
    BadgeDefinition("first_entry", "Getting Started", "Log your first entry.", "longest", 1),
    BadgeDefinition("streak_3", "On a Roll", "Reach a 3-day streak.", "longest", 3),
    BadgeDefinition("streak_7", "One Week Strong", "Reach a 7-day streak.", "longest", 7),
    BadgeDefinition("streak_30", "Monthly Master", "Reach a 30-day streak.", "longest", 30),
    BadgeDefinition("streak_100", "Centurion", "Reach a 100-day streak.", "longest", 100),
    BadgeDefinition("streak_365", "Year of Dedication", "Reach a 365-day streak.", "longest", 365),
)


@dataclass(frozen=True, slots=True)
class EarnedBadge:
    code: str
    label: str
    description: str
    earned: bool


def evaluate_badges(*, current_streak: int, longest_streak: int) -> list[EarnedBadge]:
    """Return every badge with an `earned` flag, given the streak stats."""
    metrics = {"current": current_streak, "longest": longest_streak}
    return [
        EarnedBadge(
            code=b.code,
            label=b.label,
            description=b.description,
            earned=metrics[b.metric] >= b.threshold,
        )
        for b in BADGES
    ]
