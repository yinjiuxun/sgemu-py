"""ID pool (port of Core/IDGenerator.go)."""

from __future__ import annotations

import queue
from typing import Optional, Tuple


class IDGenerator:
    """Pre-filled queue of uint32 IDs (Go IDGen)."""

    def __init__(self, pool_size: int = 3000, start_num: int = 1) -> None:
        self._q: queue.Queue[int] = queue.Queue(maxsize=pool_size)
        n = start_num
        for _ in range(pool_size):
            self._q.put(n)
            n += 1
        self._last = n

    def next_id(self) -> Tuple[int, bool]:
        try:
            return self._q.get_nowait(), True
        except queue.Empty:
            return 0, False

    def return_id(self, i: int) -> None:
        try:
            self._q.put_nowait(i)
        except queue.Full:
            pass
