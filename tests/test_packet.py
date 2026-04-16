"""Tests for core.packet.Packet."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.packet import Packet, PacketError


def test_write_read_uint16() -> None:
    p = Packet(16)
    p.write_uint16(0x1234)
    p.index = 0
    assert p.read_uint16() == 0x1234


def test_write_len() -> None:
    p = Packet(16)
    p.write_byte(0xAA)
    p.index = 3
    p.write_byte(0x05)
    p.write_byte(0x06)
    p.write_len()
    assert p.buffer[1] == 0 and p.buffer[2] == 2


def test_big_endian() -> None:
    p = Packet(16)
    p.write_uint32(0xDEADBEEF)
    assert bytes(p.buffer[:4]) == b"\xDE\xAD\xBE\xEF"
