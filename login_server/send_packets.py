"""Outgoing login packets (port of LoginServer/SendPackets.go)."""

from __future__ import annotations

import socket
from typing import TYPE_CHECKING

from sg.config import get_config
from sg.opcodes import Login as LC
from sg.sg_packet import SGPacket

if TYPE_CHECKING:
    from .client import LClient


async def send_message(c: "LClient", errcode: int, msg: str) -> None:
    packet = SGPacket(len(msg) + 20)
    packet.write_header(LC.CSM_REGISTER)
    if errcode == 0:
        pass
    elif errcode == 1:
        packet.write_byte(0)
    else:
        packet.write_byte(4)
        packet.write_string(msg)
    packet.w_skip(2)
    await c.send(packet)


async def send_to_game_server(c: "LClient", username: str) -> None:
    cfg = get_config()
    packet = SGPacket(20)
    packet.write_header(LC.SM_SENDIP)
    packet.index -= 1
    gs_ip = cfg.ls.wanip
    ip = socket.inet_aton(gs_ip)
    packet.write_bytes(bytes([ip[3], ip[2], ip[1], ip[0]]))
    packet.write_uint16(cfg.gs.port & 0xFFFF)
    packet.write_byte(0x0C)
    packet.write_byte(1)
    packet.write_string(username)
    await c.send(packet)


async def send_welcome(c: "LClient") -> None:
    packet = SGPacket(40)
    packet.write_header(0x7E)
    packet.buffer[4] = 0x1B
    packet.write_raw_string("SERVER CONNECTED\n")
    await c.send_raw(packet)
