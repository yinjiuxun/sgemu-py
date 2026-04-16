"""Serialized task queue (port of Core/Runner.go)."""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional, Union

log = logging.getLogger(__name__)

Func = Callable[[], None]


class Runner:
    """Runs sync callables sequentially on a dedicated asyncio task."""

    def __init__(self, size: int = 10000) -> None:
        self._q: asyncio.Queue[Optional[Func]] = asyncio.Queue(maxsize=size)
        self._task: Optional[asyncio.Task[None]] = None
        self._stopped = asyncio.Event()

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="runner")

    async def _run(self) -> None:
        loop = asyncio.get_event_loop()
        while True:
            f = await self._q.get()
            if f is None:
                self._stopped.set()
                return
            try:
                await loop.run_in_executor(None, f)
            except Exception:
                log.exception("Runner task failed")

    def add(self, f: Func) -> None:
        self._q.put_nowait(f)

    async def stop_and_wait(self) -> None:
        await self._q.put(None)
        if self._task:
            await self._task
            self._task = None
