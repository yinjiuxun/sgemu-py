"""Login client connection (port of LoginServer/LClient.go)."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
from typing import TYPE_CHECKING, Optional

from data.login_queue import LoginQueue
from sg.cipher import encrypt_packet, should_encrypt_send
from sg.sg_packet import SGPacket, read_packet_from_stream

from . import handlers
from .send_packets import send_welcome

if TYPE_CHECKING:
    from .server import LoginServer

log = logging.getLogger(__name__)


class LClient:
    def __init__(
        self,
        server: "LoginServer",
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
        self.temp_user = None
        self.disconnecting = False

    async def run(self) -> None:
        try:
            log.info("Login client CONNECTED from %s", self.ip)
            self.packet = SGPacket()
            self.packet.index = 0
            await send_welcome(self)
            await self._receive_loop()
        except (ConnectionError, asyncio.CancelledError, BrokenPipeError) as e:
            log.info("Connection terminated: %s", e)
        except Exception as e:
            log.exception("Unexpected error in client loop: %s", e)
        finally:
            await self._on_disconnect()

    async def _receive_loop(self) -> None:
        assert self.packet is not None

        async def on_pkt(p: SGPacket) -> None:
            if not p.buffer:
                return
            op = p.read_byte()
            fn = handlers.HANDLERS.get(op)
            if fn is None:
                hexdump = " ".join(f"{b:02x}" for b in bytes(p.buffer[:64]))
                log.warning(
                    "unregistered opcode %s (0x%02x)  payload(%d bytes): %s",
                    op, op, len(p.buffer), hexdump,
                )
                return
            log.info("dispatch opcode %s (0x%02x) -> %s", op, op, fn.__name__)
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
        raw = bytes(packet.buffer[: packet.index])
        op_byte = raw[3] if len(raw) > 3 else 0
        hexdump = " ".join(f"{b:02x}" for b in raw[:64])
        log.info("send op %s (0x%02x) %d bytes: %s", op_byte, op_byte, len(raw), hexdump)
        self.writer.write(raw)
        await self.writer.drain()

    async def send_raw(self, packet: SGPacket) -> None:
        packet.write_len()
        self.writer.write(bytes(packet.buffer[: packet.index]))
        await self.writer.drain()

    async def _on_disconnect(self) -> None:
        if self.disconnecting:
            return
        self.disconnecting = True
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass
        log.info("Login client disconnected %s", self.ip)
