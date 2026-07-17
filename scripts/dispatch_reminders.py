"""Reminder dispatch worker entrypoint.

Run this on a schedule (cron every minute, a Celery beat task, or a Kubernetes
CronJob) to deliver due reminders:

    python -m scripts.dispatch_reminders

It opens a DB session, dispatches everything currently due through the
configured notification channel, reschedules each reminder, and exits.
When push notifications are added, only `get_notification_channel()` changes —
this script stays the same.
"""

from __future__ import annotations

import asyncio

from app.core.logging import get_logger, setup_logging
from app.database.session import AsyncSessionLocal, engine
from app.modules.reminders.services import ReminderDispatchService

logger = get_logger(__name__)


async def main() -> None:
    setup_logging()
    async with AsyncSessionLocal() as session:
        dispatcher = ReminderDispatchService(session)
        count = await dispatcher.dispatch_due()
        logger.info("reminders_dispatched", count=count)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
