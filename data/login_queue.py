"""Login handoff queue (simplified from Data/Queue.go for single-process)."""

from __future__ import annotations

import threading
import time
from typing import Dict, Optional, Tuple


class LoginQueue:
    """Maps client IP -> user id for a short window after login."""

    def __init__(self, ttl_seconds: float = 10.0) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._entries: Dict[str, Tuple[str, float]] = {}

    def add(self, ip: str, user_id: str) -> None:
        with self._lock:
            self._entries[ip] = (user_id, time.monotonic())

    def check(self, ip: str) -> Tuple[Optional[str], bool]:
        with self._lock:
            self._purge_locked()
            ent = self._entries.pop(ip, None)
            if ent is None:
                return None, False
            return ent[0], True

    def _purge_locked(self) -> None:
        now = time.monotonic()
        dead = [k for k, (_, t) in self._entries.items() if now - t > self._ttl]
        for k in dead:
            del self._entries[k]
