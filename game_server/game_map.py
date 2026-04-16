"""Per-map state (port of GameServer/Map.go)."""

from __future__ import annotations

import asyncio
import logging
from enum import IntEnum
from typing import TYPE_CHECKING, Dict, Optional

if TYPE_CHECKING:
    from .client import GClient

log = logging.getLogger(__name__)


class MapType(IntEnum):
    BASE_ZONE = 0
    PEACE_ZONE = 1
    BATTLE_ZONE = 2


class GameMap:
    def __init__(self, map_id: int, typ: MapType) -> None:
        self.map_id = map_id
        self.type = typ
        self.players: Dict[int, "GClient"] = {}
        self.lock = asyncio.Lock()

    async def on_player_join(self, c: "GClient") -> None:
        async with self.lock:
            c.map = self
            self.players[c.id] = c

    async def on_player_appear(self, c: "GClient") -> None:
        from . import send_packets as sp

        async with self.lock:
            clients = list(self.players.values())
        for other in clients:
            await c.send(sp.player_appear(other))
        for other in clients:
            if other is not c:
                await other.send(sp.player_appear(c))

    async def on_leave(self, c: "GClient") -> None:
        from . import send_packets as sp

        await sp.send_player_leave(c)
        async with self.lock:
            self.players.pop(c.id, None)

    async def send_all_except(self, packet, except_client: Optional["GClient"] = None) -> None:
        async with self.lock:
            clients = [cl for cl in self.players.values() if cl is not except_client]
        for cl in clients:
            await cl.send(packet)

    async def send_all(self, packet) -> None:
        await self.send_all_except(packet, None)
