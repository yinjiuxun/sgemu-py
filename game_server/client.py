"""Game client connection (port of GameServer/GClient.go)."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Dict, Optional

from data import models as M
from data import data_loader as dl
from data.login_queue import LoginQueue
from data.models import Unit
from sg.cipher import encrypt_packet, should_encrypt_send
from sg.sg_packet import SGPacket, read_packet_from_stream

from . import handlers
from . import send_packets as sp
from .game_map import GameMap, MapType

if TYPE_CHECKING:
    from .server import GameServer

log = logging.getLogger(__name__)


class GClient:
    def __init__(
        self,
        server: "GameServer",
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        login_queue: LoginQueue,
    ) -> None:
        self.server = server
        self.reader = reader
        self.writer = writer
        self.login_queue = login_queue
        peer = writer.get_extra_info("peername")
        self.ip = peer[0] if peer else ""
        self.key = 0
        self.packet: Optional[SGPacket] = None
        self.disconnecting = False
        self.id = 0
        self.player: Optional[M.Player] = None
        self.units: Dict[int, Unit] = {}
        self.map: Optional[GameMap] = None

    async def run(self) -> None:
        try:
            uid, ok = self.login_queue.check(self.ip)
            if not ok:
                log.warning("Login queue miss for %s", self.ip)
                return
            client_id, ok2 = self.server.idg.next_id()
            if not ok2:
                log.warning("No client ids")
                return
            self.player = M.get_player_by_user_id(uid)
            self.units = {}
            for _, unitdb in list(self.player.units_data.items()):
                uid2, ok3 = self.server.idg.next_id()
                if not ok3:
                    log.warning("No unit ids")
                    return
                udata = dl.units.get(unitdb.name)
                if not udata:
                    log.warning("Unknown unit %s", unitdb.name)
                    continue
                self.units[uid2] = Unit(unitdb, uid2, self.player, udata, 0, 0)
            self.id = client_id
            self.player.map_id = 100106
            map_id = self.player.map_id
            m = self.server.maps.get(map_id)
            if m is None:
                m = GameMap(map_id, MapType.PEACE_ZONE)
                self.server.maps[map_id] = m
            self.map = m
            await m.on_player_join(self)
            await self.send_welcome()
            self.packet = SGPacket()
            self.packet.index = 0
            await self._receive_loop()
        except Exception:
            log.exception("GClient.run failed")
        finally:
            await self.on_disconnect()

    async def send_welcome(self) -> None:
        await sp.send_player_stats(self)
        await sp.send_new_units_map(self, self.units)
        for _, unit in self.units.items():
            await sp.send_unit_inventory(self, unit)
        await sp.send_player_inventory(self)
        await sp.send_map_data(self)
        await sp.send_player_names(self)
        if self.map:
            await self.map.on_player_appear(self)
        p = SGPacket(18)
        p.write_header(0x0E)
        p.write_bytes(bytes([0x04, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]))
        await self.send(p)
        p = SGPacket(13)
        p.write_header(0x0E)
        p.write_bytes(bytes([0x05, 0x00]))
        await self.send(p)

    async def _receive_loop(self) -> None:
        assert self.packet is not None

        async def on_pkt(p: SGPacket) -> None:
            op = p.read_byte()
            fn = handlers.HANDLERS.get(op)
            if fn is None:
                log.warning("unregistered game opcode %s", op)
                return
            await fn(self, p)

        while True:
            err = await read_packet_from_stream(self.packet, self.reader, on_pkt)
            if err != 0:
                return

    async def send(self, packet: SGPacket) -> None:
        if not packet.encrypted:
            op = packet.buffer[3]
            if should_encrypt_send(op):
                packet.w_skip(2)
                encrypt_packet(memoryview(packet.buffer)[: packet.index], self.key)
                packet.encrypted = True
                self.key = (self.key + 1) & 0xFF
        packet.write_len()
        self.writer.write(bytes(packet.buffer[: packet.index]))
        await self.writer.drain()

    async def send_raw(self, packet: SGPacket) -> None:
        packet.write_len()
        self.writer.write(bytes(packet.buffer[: packet.index]))
        await self.writer.drain()

    async def on_disconnect(self) -> None:
        if self.disconnecting:
            return
        self.disconnecting = True
        if self.map:
            await self.map.on_leave(self)
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass
        for uid in list(self.units.keys()):
            self.server.idg.return_id(uid)
        if self.player:
            self.server.idg.return_id(self.id)
            try:
                M.save_player(self.player)
            except Exception:
                log.exception("save_player on disconnect")
