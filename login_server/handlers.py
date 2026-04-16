"""Login packet handlers (port of LoginServer/RecvPacketHandle.go)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Awaitable, Callable, Dict

from data import database as db
from data import models as M
from sg.opcodes import Login as LC
from sg.sg_packet import SGPacket

from .send_packets import send_message, send_to_game_server

if TYPE_CHECKING:
    from .client import LClient

log = logging.getLogger(__name__)

_FACTION_BLOB = (Path(__file__).resolve().parent / "faction_blob.bin").read_bytes()

HANDLERS: Dict[int, Callable[["LClient", SGPacket], Awaitable[None]]] = {}


def register_handlers() -> None:
    HANDLERS.clear()
    HANDLERS[LC.CSM_WELCOME] = on_welcome
    HANDLERS[LC.CM_WELCOME2] = on_welcome2
    HANDLERS[LC.CSM_REGISTER] = on_register
    HANDLERS[LC.CM_LOGIN] = on_login
    HANDLERS[LC.CM_LWELCOME] = on_login_welcome
    HANDLERS[LC.CSM_FACTION_DATA] = on_faction_data
    HANDLERS[LC.CM_PLANET_DATA] = on_planet_data
    HANDLERS[LC.CM_REGISTER_DONE] = on_register_done
    HANDLERS[LC.CS_FRIEND_SELECT] = on_friend_select


async def on_welcome(c: "LClient", p: SGPacket) -> None:
    log.debug("OnWelcome")
    packet = SGPacket(15)
    packet.write_header(LC.CSM_WELCOME)
    packet.write_uint16(46381)
    packet.write_uint16(168)
    packet.w_skip(1)
    await c.send(packet)


async def on_welcome2(c: "LClient", p: SGPacket) -> None:
    branch = p.read_byte()
    if branch == 0:
        packet = SGPacket(20)
        packet.write_header(LC.SM_SENDIP)
        packet.index -= 1
        ip = c.server.login_ip_packed
        packet.write_bytes(bytes([ip[3], ip[2], ip[1], ip[0]]))
        packet.write_uint16(c.server.login_port)
        packet.write_byte(0)
        packet.write_byte(0)
        await c.send(packet)
    elif branch == 1:
        packet = SGPacket(200)
        packet.write_header(LC.SM_WELCOME2)
        packet.write_bytes(
            bytes(
                [
                    0x00,
                    0x21,
                    0x78,
                    0x9C,
                    0x63,
                    0x64,
                    0x70,
                    0xD3,
                    0xAF,
                    0x71,
                    0xE0,
                    0xDE,
                    0xC1,
                    0x18,
                    0x9C,
                    0x91,
                    0x58,
                    0x52,
                    0x92,
                    0x5A,
                    0x94,
                    0x9A,
                    0xE2,
                    0x9E,
                    0x98,
                    0x93,
                    0x58,
                    0x51,
                    0xC9,
                    0x00,
                    0x00,
                    0x5D,
                    0x17,
                    0x08,
                    0x01,
                ]
            )
        )
        await c.send(packet)


async def on_planet_data(c: "LClient", p: SGPacket) -> None:
    out = SGPacket(200)
    out.write_header(LC.CS_PLANET_DATA)
    out.write_byte(1)
    out.write_int16(0)
    out.write_string("Hell")
    out.write_byte(2)
    out.write_byte(7)
    out.write_int32(0)
    out.w_skip(3)
    out.write_int16(100)
    out.write_int16(100)
    out.write_int32(3 * 100000)
    out.write_int16(10)
    out.write_byte(1)
    out.write_byte(1)
    out.write_int32(0x00)
    out.write_byte(0)
    out.write_int16(0)
    await c.send(out)


async def on_register(c: "LClient", p: SGPacket) -> None:
    user = p.read_len_string()
    password = p.read_len_string()
    email = p.read_len_string()
    ec, s = M.check_user(user, email, password)
    if ec == 1:
        c.temp_user = M.User("", user, email, password)
    await send_message(c, ec, s)


async def on_friend_select(c: "LClient", p: SGPacket) -> None:
    p.read_len_string()
    packet = SGPacket(20)
    packet.write_header(LC.SM_FRIEND_SELECT)
    packet.write_byte(0)
    await c.send(packet)


async def on_register_done(c: "LClient", p: SGPacket) -> None:
    if c.temp_user is None:
        return
    player = M.new_player()
    player.faction = p.read_int32()
    player.avatar = p.read_byte()
    p.r_skip(1)
    player.tactics = p.read_byte()
    player.clout = p.read_byte()
    player.education = p.read_byte()
    player.mech_apt = p.read_byte()
    player.name = c.temp_user.user
    c.temp_user.id = db.new_id()
    if M.register_user(c.temp_user):
        player.id = db.new_id()
        player.user_id = c.temp_user.id
        M.set_default_stats(player)
        M.register_player(player)
    c.temp_user = None


async def on_login_welcome(c: "LClient", p: SGPacket) -> None:
    packet = SGPacket(20)
    packet.write_header(LC.SM_REG_METHOD)
    packet.write_byte(1)
    packet.write_byte(0)
    await c.send(packet)


async def on_faction_data(c: "LClient", p: SGPacket) -> None:
    packet = SGPacket(1000)
    packet.write_header(LC.CSM_FACTION_DATA)
    packet.write_bytes(_FACTION_BLOB)
    await c.send(packet)


async def on_login(c: "LClient", p: SGPacket) -> None:
    user = p.read_len_string()
    password = p.read_len_string()
    ec, s, uid = M.login(user, password)
    await send_message(c, ec, s)
    if ec == 0:
        c.login_queue.add(c.ip, uid)
        await send_to_game_server(c, user)
