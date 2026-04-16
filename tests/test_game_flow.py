"""Handler-level tests for game server (no full TCP / MongoDB required)."""

from __future__ import annotations

import asyncio
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game_server import handlers
from sg.opcodes import Game as GC
from sg.sg_packet import SGPacket


class _MockGameClient:
    """Minimal client with async send that stores packets (no encryption)."""

    __slots__ = ("sent",)

    def __init__(self) -> None:
        self.sent: list[SGPacket] = []

    async def send(self, packet: SGPacket) -> None:
        self.sent.append(packet)


def test_ping_pong() -> None:
    async def run() -> None:
        c = _MockGameClient()
        p = SGPacket()
        p.buffer = bytearray([0x58]) + struct.pack(">hh", 5, 16)
        p.index = 1
        await handlers.on_ping(c, p)
        assert len(c.sent) == 1
        out = c.sent[0]
        assert out.buffer[3] == GC.SM_PONG
        out.index = 5
        assert out.read_int16() == 5
        assert out.read_int16() == 16

    asyncio.run(run())


def test_lab_enter_echo() -> None:
    async def run() -> None:
        c = _MockGameClient()
        val = 0x12345678
        p = SGPacket()
        p.buffer = bytearray([GC.CSM_LAB_ENTER]) + struct.pack(">i", val)
        p.index = 1
        await handlers.on_lab_enter(c, p)
        assert len(c.sent) == 1
        out = c.sent[0]
        assert out.buffer[3] == GC.CSM_LAB_ENTER
        out.index = 5
        assert out.read_byte() == 0
        assert out.read_int32() == val

    asyncio.run(run())
