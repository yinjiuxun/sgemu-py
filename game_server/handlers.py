"""Game packet handlers (port of GameServer/RecvPacketHandle.go)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Awaitable, Callable, Dict

from data import data_loader as dl
from data import models as M
from sg.opcodes import Game as GC
from sg.sg_packet import SGPacket

from . import player_actions as pa
from . import send_packets as sp
from .game_map import GameMap, MapType

if TYPE_CHECKING:
    from .client import GClient

log = logging.getLogger(__name__)

HANDLERS: Dict[int, Callable[["GClient", SGPacket], Awaitable[None]]] = {}


def register_handlers() -> None:
    HANDLERS.clear()
    HANDLERS[GC.CSM_CHAT] = on_chat
    HANDLERS[GC.CM_PING] = on_ping
    HANDLERS[GC.CSM_MOVE] = on_move
    HANDLERS[GC.CM_PROFILE] = on_profile_request
    HANDLERS[GC.CM_LEAVE_PROFILE] = on_profile_leave
    HANDLERS[GC.CM_SHOP_REQUEST] = on_shop_request
    HANDLERS[GC.CSM_GAME_ENTER] = on_game_enter
    HANDLERS[GC.CM_DISCONNECT] = on_disconnect_packet
    HANDLERS[GC.CSM_LAB_ENTER] = on_lab_enter
    HANDLERS[GC.CM_UNIT_EDIT] = on_unit_edit
    HANDLERS[GC.CM_MAPCHANGE_REQUEST] = on_map_change_request
    HANDLERS[GC.CSM_PLAYER_NAME] = on_name_request


async def on_chat(c: "GClient", p: SGPacket) -> None:
    p.read_byte()
    text = p.read_len_string()
    await sp.send_normal_chat(c, text)


async def on_ping(c: "GClient", p: SGPacket) -> None:
    packet = SGPacket(20)
    packet.write_header(GC.SM_PONG)
    packet.write_int16(p.read_int16())
    packet.write_int16(p.read_int16())
    await c.send(packet)


async def on_lab_enter(c: "GClient", p: SGPacket) -> None:
    packet = SGPacket(20)
    packet.write_header(GC.CSM_LAB_ENTER)
    packet.write_byte(0)
    packet.write_int32(p.read_int32())
    packet.write_int16(0)
    packet.write_byte(0)
    await c.send(packet)


async def on_game_enter(c: "GClient", p: SGPacket) -> None:
    typ = p.read_byte()
    if typ == 1:
        packet = SGPacket(21)
        packet.write_header(GC.CSM_GAME_ENTER)
        packet.write_byte(typ)
        packet.write_int32(p.read_int32())
        packet.write_int32(0)
        packet.write_byte(0)
        await c.send(packet)
    elif typ == 2:
        packet = SGPacket(17)
        packet.write_header(GC.CSM_GAME_ENTER)
        packet.write_byte(4)
        packet.write_byte(1)
        packet.write_int32(0)
        await c.send(packet)


async def on_name_request(c: "GClient", p: SGPacket) -> None:
    await sp.send_player_names(c)


async def on_move(c: "GClient", p: SGPacket) -> None:
    p.r_skip(6)
    tp = p.read_byte()
    if tp == 0x16:
        uid = p.read_uint32()
        x = p.read_int16()
        y = p.read_int16()
        if uid == c.id:
            c.player.x = x
            c.player.y = y
        else:
            unit = c.units.get(uid)
            if unit is None:
                log.warning("move unknown id %s", uid)
                return
            unit.x = x
            unit.y = y
        packet = SGPacket(50)
        packet.write_header(GC.CSM_MOVE)
        packet.write_int16(0)
        packet.write_uint32(c.server.ticks())
        packet.write_int16(1)
        packet.write_int16(0x0C)
        packet.write_byte(0x1A)
        packet.write_uint32(uid)
        packet.write_int16(x)
        packet.write_int16(y)
        packet.write_int16(0)
        packet.write_byte(0)
        if c.map:
            await c.map.send_all(packet)


async def on_unit_edit(c: "GClient", p: SGPacket) -> None:
    uid = p.read_uint32()
    unit = c.units.get(uid)
    if not unit:
        return
    items_remove = p.read_byte()
    for _ in range(items_remove):
        item_id = p.read_uint16()
        for i, it in enumerate(unit.db.items):
            if it is not None and it.id == item_id:
                unit.db.items[i] = None
                c.player.items[it.dbid] = it
                break
    items_equip = p.read_byte()
    for _ in range(items_equip):
        item_id = p.read_uint16()
        for dbid, item in list(c.player.items.items()):
            if item.id == item_id:
                gt = item.data().group_type
                if gt < 0 or gt >= len(unit.db.items):
                    break
                slot = unit.db.items[gt]
                if slot is None:
                    unit.db.items[gt] = item
                    del c.player.items[dbid]
                break
    name = p.read_len_string()
    if name:
        unit.db.custom_name = name
    await sp.send_player_inventory(c)
    await sp.send_unit_inventory(c, unit)
    await sp.send_unit_stats(c, unit)
    packet = SGPacket(14)
    packet.write_header(GC.CSM_LAB_ENTER)
    packet.write_bytes(bytes([0x01, 0x00, 0x00]))
    await c.send(packet)


async def on_shop_request(c: "GClient", p: SGPacket) -> None:
    p.read_int32()
    action = p.read_byte()
    if action == 1:
        await sp.send_shop_information(c)
    elif action == 2:
        uid = p.read_byte()
        uname = p.read_len_string()
        p.read_byte()
        await on_unit_buy_request(c, uid, uname)
    elif action == 3:
        await on_unit_sell_request(c, p.read_uint32())


async def on_unit_sell_request(c: "GClient", unit_id: int) -> None:
    if await pa.remove_unit(c, unit_id):
        c.player.money += 1
        await sp.send_player_stats(c)


async def on_unit_buy_request(c: "GClient", unit_id: int, unit_name: str) -> None:
    assert dl.shop_data is not None
    if unit_id >= len(dl.shop_data.shop_units):
        raise ValueError("shop unit index out of range")
    su = dl.shop_data.shop_units[unit_id]
    unit = await pa.add_unit(c, su.name, unit_name)
    if unit:
        c.player.money -= su.money
        c.player.ore -= su.ore
        c.player.silicon -= su.silicon
        c.player.uranium -= su.uranium
        c.player.sulfur -= su.sulfur
        await sp.send_player_stats(c)


async def on_profile_request(c: "GClient", p: SGPacket) -> None:
    p.read_byte()
    pid = p.read_uint32()
    if pid == c.id:
        await c.send(sp.profile_info(c, c.player))
    else:
        if c.map:
            other = c.map.players.get(pid)
            if other:
                await c.send(sp.profile_info(c, other.player))


async def on_map_change_request(c: "GClient", p: SGPacket) -> None:
    map_id = p.read_uint32()
    x, y = p.read_int16(), p.read_int16()
    map_type = p.read_byte()
    p.read_byte()
    c.player.x = x
    c.player.y = y
    m = c.server.maps.get(map_id)
    if m is None:
        m = GameMap(map_id, MapType.BATTLE_ZONE)
        c.server.maps[map_id] = m
    if c.map:
        await c.map.on_leave(c)
    c.map = m
    c.player.map_id = m.map_id
    await m.on_player_join(c)
    if m.type == MapType.BATTLE_ZONE:
        await sp.send_player_names_battle(c)
    await sp.send_player_names(c)
    await sp.send_map_data(c)
    if m.type != MapType.BATTLE_ZONE:
        await m.on_player_appear(c)
    packet = SGPacket(18)
    packet.write_header(0x0E)
    packet.write_bytes(bytes([0x04, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]))
    await c.send(packet)
    packet = SGPacket(13)
    packet.write_header(0x0E)
    packet.write_bytes(bytes([0x05, 0x00]))
    await c.send(packet)


async def on_profile_leave(c: "GClient", p: SGPacket) -> None:
    t = p.read_byte()
    cl = p.read_byte()
    e = p.read_byte()
    m = p.read_byte()
    totalp = t + cl + e + m
    if totalp <= c.player.points:
        c.player.points -= totalp
        c.player.tactics += t
        c.player.clout += cl
        c.player.education += e
        c.player.mech_apt += m


async def on_disconnect_packet(c: "GClient", p: SGPacket) -> None:
    await c.on_disconnect()
