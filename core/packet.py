"""Binary packet buffer with big-endian read/write (port of Core/Packet.go)."""

from __future__ import annotations

import math
import struct
from typing import Union

BYTES_ORDER = ">"  # big-endian


class PacketError(Exception):
    """Raised when reading past packet bounds."""


class Packet:
    """Mutable binary buffer with an index cursor."""

    __slots__ = ("buffer", "index")

    def __init__(self, size: int = 1024) -> None:
        self.buffer = bytearray(size)
        self.index = 0

    @classmethod
    def from_bytes(cls, data: bytes) -> "Packet":
        p = cls(len(data))
        p.buffer[:] = data
        p.index = len(data)
        return p

    @classmethod
    def from_ref(cls, data: Union[bytearray, bytes]) -> "Packet":
        p = cls(0)
        if isinstance(data, bytes):
            p.buffer = bytearray(data)
        else:
            p.buffer = data
        p.index = 0
        return p

    def _w_check(self, size: int) -> None:
        need = self.index + size
        if need > len(self.buffer):
            grow = need - len(self.buffer)
            extra = grow if grow > 1024 else 1024
            self.buffer.extend(b"\x00" * extra)

    def _r_check(self, size: int) -> bool:
        return self.index + size <= len(self.buffer)

    def resize(self, new_size: int) -> None:
        if new_size > len(self.buffer):
            self.buffer.extend(b"\x00" * (new_size - len(self.buffer)))
        else:
            self.buffer[:] = self.buffer[:new_size]

    def w_skip(self, times: int) -> None:
        self._w_check(times)
        self.index += times

    def r_skip(self, times: int) -> None:
        if not self._r_check(times):
            raise PacketError("Reading outside of the packet!")
        self.index += times

    def write_byte(self, value: int) -> None:
        self._w_check(1)
        self.buffer[self.index] = value & 0xFF
        self.index += 1

    def write_len(self) -> None:
        """Write uint16(index - 3) at bytes 1-2 (matches Go Packet.WriteLen)."""
        t = self.index
        self.index = 1
        self.write_uint16(t - 3)
        self.index = t

    def write_int16(self, value: int) -> None:
        self._w_check(2)
        struct.pack_into(">h", self.buffer, self.index, value)
        self.index += 2

    def write_uint16(self, value: int) -> None:
        self._w_check(2)
        struct.pack_into(">H", self.buffer, self.index, value & 0xFFFF)
        self.index += 2

    def write_int32(self, value: int) -> None:
        self._w_check(4)
        struct.pack_into(">i", self.buffer, self.index, value)
        self.index += 4

    def write_uint32(self, value: int) -> None:
        self._w_check(4)
        struct.pack_into(">I", self.buffer, self.index, value & 0xFFFFFFFF)
        self.index += 4

    def write_int64(self, value: int) -> None:
        self._w_check(8)
        struct.pack_into(">q", self.buffer, self.index, value)
        self.index += 8

    def write_uint64(self, value: int) -> None:
        self._w_check(8)
        struct.pack_into(">Q", self.buffer, self.index, value & 0xFFFFFFFFFFFFFFFF)
        self.index += 8

    def write_float32(self, value: float) -> None:
        self.write_uint32(struct.unpack(">I", struct.pack(">f", value))[0])

    def write_float64(self, value: float) -> None:
        self.write_uint64(struct.unpack(">Q", struct.pack(">d", value))[0])

    def write_string(self, value: str, size: int) -> None:
        b = value.encode("latin-1", errors="replace")[:size]
        self._w_check(size)
        self.buffer[self.index : self.index + size] = b.ljust(size, b"\x00")[:size]
        self.index += size

    def write_raw_string(self, value: str) -> None:
        b = value.encode("latin-1", errors="replace")
        self.write_bytes(b)

    def write_bytes(self, data: bytes) -> None:
        self._w_check(len(data))
        self.buffer[self.index : self.index + len(data)] = data
        self.index += len(data)

    def read_byte(self) -> int:
        if not self._r_check(1):
            raise PacketError("Reading outside of the packet!")
        v = self.buffer[self.index]
        self.index += 1
        return v

    def read_int16(self) -> int:
        if not self._r_check(2):
            raise PacketError("Reading outside of the packet!")
        v = struct.unpack_from(">h", self.buffer, self.index)[0]
        self.index += 2
        return v

    def read_uint16(self) -> int:
        if not self._r_check(2):
            raise PacketError("Reading outside of the packet!")
        v = struct.unpack_from(">H", self.buffer, self.index)[0]
        self.index += 2
        return v

    def read_int32(self) -> int:
        if not self._r_check(4):
            raise PacketError("Reading outside of the packet!")
        v = struct.unpack_from(">i", self.buffer, self.index)[0]
        self.index += 4
        return v

    def read_uint32(self) -> int:
        if not self._r_check(4):
            raise PacketError("Reading outside of the packet!")
        v = struct.unpack_from(">I", self.buffer, self.index)[0]
        self.index += 4
        return v

    def read_int64(self) -> int:
        if not self._r_check(8):
            raise PacketError("Reading outside of the packet!")
        v = struct.unpack_from(">q", self.buffer, self.index)[0]
        self.index += 8
        return v

    def read_uint64(self) -> int:
        if not self._r_check(8):
            raise PacketError("Reading outside of the packet!")
        v = struct.unpack_from(">Q", self.buffer, self.index)[0]
        self.index += 8
        return v

    def read_float32(self) -> float:
        u = self.read_uint32()
        return struct.unpack(">f", struct.pack(">I", u))[0]

    def read_float64(self) -> float:
        u = self.read_uint64()
        return struct.unpack(">d", struct.pack(">Q", u))[0]

    def read_bytes(self, size: int) -> bytes:
        if not self._r_check(size):
            raise PacketError("Reading outside of the packet!")
        data = bytes(self.buffer[self.index : self.index + size])
        self.index += size
        return data

    def read_string(self, size: int) -> str:
        return self.read_bytes(size).decode("latin-1", errors="replace")

    def clone(self) -> "Packet":
        pn = Packet(self.index + 2)
        pn.buffer[: self.index] = self.buffer[: self.index]
        pn.index = self.index
        return pn

    def to_bytes(self) -> bytes:
        return bytes(self.buffer[: self.index])

    def __repr__(self) -> str:
        return f"Packet(len={self.index}, data={self.buffer[: self.index]!r})"
