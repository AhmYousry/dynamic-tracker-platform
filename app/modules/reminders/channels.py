"""Notification delivery seam.

This is the extension point for push notifications. The dispatcher depends only
on the `NotificationChannel` Protocol, so adding push/email/SMS later means
implementing the Protocol and returning it from `get_notification_channel()` —
no changes to the dispatcher or reminder service.

Example future channel:

    class PushNotificationChannel:
        def __init__(self, fcm_client): ...
        async def send(self, n: ReminderNotification) -> None:
            await self._fcm.send(token=..., title=n.title, ...)

You can also compose several channels (fan-out) behind a `MultiChannel`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ReminderNotification:
    """The payload handed to a channel when a reminder fires."""

    reminder_id: uuid.UUID
    user_id: uuid.UUID
    tracker_id: uuid.UUID | None
    title: str
    fired_at: datetime


@runtime_checkable
class NotificationChannel(Protocol):
    async def send(self, notification: ReminderNotification) -> None: ...


class LogNotificationChannel:
    """Default channel — records the firing. Stands in until push is wired up."""

    async def send(self, notification: ReminderNotification) -> None:
        logger.info(
            "reminder_fired",
            reminder_id=str(notification.reminder_id),
            user_id=str(notification.user_id),
            tracker_id=(
                str(notification.tracker_id) if notification.tracker_id else None
            ),
            title=notification.title,
            fired_at=notification.fired_at.isoformat(),
        )


def get_notification_channel() -> NotificationChannel:
    """Factory — swap the implementation here to enable push notifications."""
    return LogNotificationChannel()
