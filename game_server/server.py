"""Game TCP server (port of GameServer/GServer.go)."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Dict, Optional

from data import models as M
from data.login_queue import LoginQueue
from sg.config import ConfigData

from . import handlers
from .client import GClient
from .game_map import GameMap, MapType

log = logging.getLogger(__name__)


class GameServer:
    def __init__(self, cfg: ConfigData, login_queue: LoginQueue) -> None:
        self.cfg = cfg
        self.login_queue = login_queue
        self.maps: Dict[int, GameMap] = {}
        from core.id_gen import IDGenerator
        from core.runner import Runner

        self.idg = IDGenerator()
        self.run = Runner()
        self.db_run = Runner()
        self.server_time = time.time()
        self._server: Optional[asyncio.AbstractServer] = None
        self._save_task: Optional[asyncio.Task[None]] = None
        self._closing = False

    def ticks(self) -> int:
        return int((time.time() - self.server_time) * 1e9 / 10_000_000)

    async def start(self) -> None:
        handlers.register_handlers()
        await self.run.start()
        await self.db_run.start()
        self.maps[100706] = GameMap(100706, MapType.BASE_ZONE)
        self.maps[100106] = GameMap(100106, MapType.BASE_ZONE)
        self._server = await asyncio.start_server(
            self._accept, self.cfg.gs.ip, self.cfg.gs.port
        )
        for s in self._server.sockets or []:
            log.info("GameServer listening on %s", s.getsockname())
        self._save_task = asyncio.create_task(self._save_loop())

    async def _save_loop(self) -> None:
        while not self._closing:
            await asyncio.sleep(60.0)
            await self.save_players()

    async def save_players(self) -> None:
        log.info("Saving players...")
        for m in self.maps.values():
            async with m.lock:
                clients = list(m.players.values())
            for c in clients:
                pl = c.player
                if pl:

                    def _save(p: M.Player = pl) -> None:
                        M.save_player(p)

                    self.db_run.add(_save)

    async def enqueue_map_send(self, map_obj: GameMap, packet) -> None:
        await map_obj.send_all(packet)

    async def _accept(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            writer.transport.set_write_buffer_limits(high=256 * 1024)
        except Exception:
            pass
        client = GClient(self, reader, writer, self.login_queue)
        try:
            await client.run()
        except Exception:
            log.exception("Game client error")
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def close(self) -> None:
        self._closing = True
        if self._save_task:
            self._save_task.cancel()
            try:
                await self._save_task
            except asyncio.CancelledError:
                pass
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        await self.run.stop_and_wait()
        await self.db_run.stop_and_wait()
