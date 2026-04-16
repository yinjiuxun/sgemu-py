"""Tests for sg.sg_packet (framing, header, stream reader)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sg.cipher import encrypt_packet
from sg.color import HELP_COLOR, n_color
from sg.sg_packet import SGPacket, build_length_prefix, read_packet_from_stream


def test_write_header() -> None:
    p = SGPacket(16)
    p.write_header(0x2A)
    assert p.index == 5
    assert p.buffer[0] == 0xAA
    assert p.buffer[1] == 0 and p.buffer[2] == 0
    assert p.buffer[3] == 0x2A
    assert p.buffer[4] == 0


def test_write_read_len_string() -> None:
    p = SGPacket(64)
    p.write_string("hello")
    p.index = 0
    assert p.read_len_string() == "hello"


def test_write_read_color() -> None:
    c = n_color(0x46, 0xFA, 0xC8)
    p = SGPacket(16)
    p.write_color(c)
    p.index = 0
    assert p.read_color() == HELP_COLOR


def test_build_length_prefix() -> None:
    data = bytes([1, 2, 3])
    out = build_length_prefix(data)
    assert out[0] == 0xAA
    assert out[1:3] == (3).to_bytes(2, "big")
    assert out[3:] == data


class _ChunksReader:
    """Minimal StreamReader-like object for read_packet_from_stream tests."""

    __slots__ = ("_chunks",)

    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = list(chunks)

    async def read(self, _n: int) -> bytes:
        if not self._chunks:
            return b""
        return self._chunks.pop(0)


def test_read_packet_unencrypted() -> None:
    async def run() -> None:
        payload = bytes([0x00])
        wire = build_length_prefix(payload)
        reader = _ChunksReader([wire])
        pkt = SGPacket()
        seen: list[SGPacket] = []

        async def cb(p: SGPacket) -> None:
            seen.append(p)

        err = await read_packet_from_stream(pkt, reader, cb)
        assert err == -1
        assert len(seen) == 1
        assert seen[0].read_byte() == 0

    asyncio.run(run())


def test_read_packet_multiple_in_one_chunk() -> None:
    async def run() -> None:
        p1 = build_length_prefix(bytes([0x00]))
        p2 = build_length_prefix(bytes([0x00]))
        reader = _ChunksReader([p1 + p2])
        pkt = SGPacket()
        count = 0

        async def cb(_p: SGPacket) -> None:
            nonlocal count
            count += 1

        err = await read_packet_from_stream(pkt, reader, cb)
        assert err == -1
        assert count == 2

    asyncio.run(run())


def test_read_packet_eof() -> None:
    async def run() -> None:
        reader = _ChunksReader([b""])
        pkt = SGPacket()

        async def cb(_p: SGPacket) -> None:
            pass

        err = await read_packet_from_stream(pkt, reader, cb)
        assert err == -1

    asyncio.run(run())


def test_read_packet_bad_header() -> None:
    async def run() -> None:
        reader = _ChunksReader([b"\xBB\x00\x01"])
        pkt = SGPacket()

        async def cb(_p: SGPacket) -> None:
            pass

        err = await read_packet_from_stream(pkt, reader, cb)
        assert err == -2

    asyncio.run(run())


def test_read_packet_encrypted_invokes_callback() -> None:
    async def run() -> None:
        inner = SGPacket(64)
        inner.write_header(14)
        inner.write_byte(0xDE)
        inner.write_byte(0xAD)
        inner.w_skip(2)
        frame = bytearray(inner.buffer[: inner.index])
        encrypt_packet(frame, 0)
        plen = len(frame) - 3
        frame[1] = (plen >> 8) & 0xFF
        frame[2] = plen & 0xFF
        reader = _ChunksReader([bytes(frame)])
        pkt = SGPacket()
        seen: list[SGPacket] = []

        async def cb(p: SGPacket) -> None:
            seen.append(p)

        err = await read_packet_from_stream(pkt, reader, cb)
        assert err == -1
        assert len(seen) == 1
        assert seen[0].read_byte() == 14

    asyncio.run(run())
