"""SG float16 helpers (port of SG/float16.go)."""

from __future__ import annotations

import math
from enum import IntEnum


class FloatType(IntEnum):
    VIEW_RANGE = 0
    CD = 1


def float16_from_bits(n: int) -> float:
    return float(math.floor(float(n) / 2.0)) / 10.0


def float16_bits(n: float) -> int:
    return int(n * 20.0) & 0xFFFF


def float16_from_bits2(n: int) -> float:
    return float(math.floor(float(n) / 10.0)) / 10.0


def float16_bits2(n: float) -> int:
    return int(n * 100.0) & 0xFFFF


def float16_from_bits3(n: int) -> float:
    return float(n) / 10.0


def float16_bits3(n: float) -> int:
    return int(n * 10.0) & 0xFFFF


def float16_from_bits4(n: int) -> float:
    return float(n / 2.0) / 10.0


def float16_bits4(n: float) -> int:
    return int(n * 20.0) & 0xFFFF
