"""Delayed / periodic tasks (port of Core/Scheduler.go subset)."""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional

log = logging.getLogger(__name__)


class Scheduler:
    """Schedules async callbacks after delays."""

    def __init__(self) -> None:
        self._tasks: set[asyncio.Task[None]] = set()

    def add_minutes(self, fn: Callable[[], Awaitable[None]], minutes: float) -> None:
        async def _wrap() -> None:
            await asyncio.sleep(minutes * 60.0)
            try:
                await fn()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Scheduler callback failed")

        t = asyncio.create_task(_wrap())
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    def cancel_all(self) -> None:
        for t in self._tasks:
            t.cancel()
