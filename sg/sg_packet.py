"""SG framed packets (port of SG/SGPacket.go)."""

from __future__ import annotations

import asyncio
import struct
from typing import Awaitable, Callable, Optional, Union

from core.packet import Packet

from .cipher import decrypt_packet, should_decrypt_receive
from .color import Color
from .float16 import FloatType, float16_bits2, float16_from_bits, float16_from_bits2

BUFFER_SIZE = 1024


class SGPacket(Packet):
    """Binary packet with 0xAA framing and optional encryption."""

    __slots__ = ("encrypted",)

    def __init__(self, size: int = BUFFER_SIZE) -> None:
        super().__init__(size)
        self.encrypted = False

    @classmethod
    def from_ref(cls, data: Union[bytearray, bytes, memoryview]) -> "SGPacket":
        p = cls(0)
        if isinstance(data, memoryview):
            p.buffer = bytearray(data)
        elif isinstance(data, bytes):
            p.buffer = bytearray(data)
        else:
            p.buffer = data
        p.index = 0
        p.encrypted = False
        return p

    def write_color(self, c: Color) -> None:
        self._w_check(3)
        i = self.index
        self.buffer[i] = c.r
        self.buffer[i + 1] = c.g
        self.buffer[i + 2] = c.b
        self.index = i + 3

    def read_len_string(self) -> str:
        ln = self.read_byte()
        return Packet.read_string(self, ln)

    def write_string(self, value: str) -> None:
        b = value.encode("latin-1", errors="replace")
        self.write_byte(len(b))
        self.write_bytes(b)

    def write_header(self, op_code: int) -> None:
        self._w_check(5)
        self.write_byte(0xAA)
        self.index += 2
        self.write_byte(op_code & 0xFF)
        self.index += 1

    def read_color(self) -> Color:
        from .color import n_color

        if not self._r_check(3):
            raise RuntimeError("Reading outside of the packet!")
        i = self.index
        self.index = i + 3
        return n_color(self.buffer[i], self.buffer[i + 1], self.buffer[i + 2])

    def read_float(self, typ: FloatType) -> float:
        i = self.read_uint16()
        if typ == FloatType.VIEW_RANGE:
            return float16_from_bits(i)
        if typ == FloatType.CD:
            return float16_from_bits2(i)
        return 0.0

    def write_float(self, f: float, typ: FloatType) -> None:
        self.write_uint16(float16_bits2(f))


async def read_packet_from_stream(
    packet: SGPacket,
    reader: asyncio.StreamReader,
    callback: Callable[[SGPacket], Union[None, Awaitable[None]]],
) -> int:
    """
    Read framed 0xAA packets. Accumulates into packet.buffer; packet.index = received byte count.
    Returns -1 on EOF, -2 bad header, -3 decrypt failure.
    """
    import logging as _logging
    _log = _logging.getLogger("sg.sg_packet")
    while True:
        try:
            chunk = await reader.read(4096)
        except (ConnectionError, asyncio.CancelledError):
            return -1
        if not chunk:
            return -1
        _log.info("raw recv %d bytes: %s", len(chunk), " ".join(f"{b:02x}" for b in chunk[:96]))

        need = packet.index + len(chunk)
        if need > len(packet.buffer):
            packet.resize(need + 1024)
        packet.buffer[packet.index : packet.index + len(chunk)] = chunk
        packet.index += len(chunk)

        while packet.index > 2:
            size = packet.index
            p = packet
            p.index = 0
            if p.read_byte() != 0xAA:
                return -2
            length = int(p.read_uint16())
            p.index = size  # restore receive cursor (matches Go)
            if len(packet.buffer) < length:
                packet.resize(length + 10)
            if size >= length + 3:
                temp = bytearray(packet.buffer[: length + 3])
                op = packet.buffer[3]
                if should_decrypt_receive(op):
                    dec, ok = decrypt_packet(temp)
                    if not ok:
                        _log.warning("decrypt FAILED for op=0x%02x len=%d", op, length)
                        return -3
                    _log.info("decrypted op=0x%02x -> dec[0]=0x%02x dec len=%d", op, dec[0] if dec else -1, len(dec))
                    payload = dec
                else:
                    payload = memoryview(temp)[3 : length + 3]
                    payload = bytearray(payload)
                cb_pkt = SGPacket.from_ref(payload)
                res = callback(cb_pkt)
                if asyncio.iscoroutine(res):
                    await res
                if size > length + 3:
                    remainder = size - (length + 3)
                    packet.buffer[:remainder] = packet.buffer[length + 3 : size]
                    packet.index = remainder
                else:
                    packet.index = 0
                    if len(packet.buffer) > 4048:
                        packet.buffer = bytearray(BUFFER_SIZE)
            else:
                break


def build_length_prefix(data: bytes) -> bytes:
    """For tests: full TCP bytes for one SG frame (length = len(data))."""
    return bytes([0xAA]) + struct.pack(">H", len(data)) + data
