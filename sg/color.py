"""RGB colors (port of SG/Color.go)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Color:
    r: int
    g: int
    b: int


def n_color(r: int, g: int, b: int) -> Color:
    return Color(r & 0xFF, g & 0xFF, b & 0xFF)


RED = n_color(255, 0, 0)
GREEN = n_color(0, 255, 0)
BLUE = n_color(0, 0, 255)
BLACK = n_color(0, 0, 0)
WHITE = n_color(255, 255, 255)
HELP_COLOR = n_color(0x46, 0xFA, 0xC8)
