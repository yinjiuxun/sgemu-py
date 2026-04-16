"""Outgoing game packets (port of GameServer/SendPackets.go)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from data import data_loader as dl
from data.models import Player, Unit
from sg.color import HELP_COLOR, WHITE
from sg.opcodes import Game as GC
from sg.sg_packet import SGPacket

if TYPE_CHECKING:
    from .client import GClient

log = logging.getLogger(__name__)


async def send_normal_chat(c: "GClient", text: str) -> None:
    packet = SGPacket(30 + len(text))
    packet.write_header(GC.CSM_CHAT)
    packet.write_byte(0)
    packet.write_uint32(c.id)
    packet.write_string(text)
    packet.write_color(WHITE)
    packet.write_byte(0)
    await c.server.enqueue_map_send(c.map, packet)


async def help_chat_packet(text: str) -> SGPacket:
    packet = SGPacket(30 + len(text))
    packet.write_header(GC.CSM_CHAT)
    packet.write_byte(0x15)
    packet.write_string(text)
    packet.write_color(HELP_COLOR)
    return packet


async def send_help_chat(c: "GClient", text: str) -> None:
    await c.send(await help_chat_packet(text))


def custom_chat_packet(text: str, color) -> SGPacket:
    packet = SGPacket(30 + len(text))
    packet.write_header(GC.CSM_CHAT)
    packet.write_byte(3)
    packet.write_string(text)
    packet.write_color(color)
    return packet


def player_appear(c: "GClient") -> SGPacket:
    packet = SGPacket(44)
    packet.write_header(GC.SM_PLAYER_APPEAR)
    packet.write_byte(0)
    packet.write_byte(c.player.avatar)
    packet.write_string(c.player.name)
    packet.write_string("")
    packet.write_uint32(c.id)
    packet.write_uint32(13)
    packet.write_int16(c.player.x)
    packet.write_int16(c.player.y)
    packet.write_int16(28)
    packet.write_byte(0)
    packet.write_byte(0)
    packet.write_int16(0)
    return packet


async def send_map_data(client: "GClient") -> None:
    from .game_map import MapType

    packet = SGPacket(198)
    packet.write_header(GC.SM_MAP_LOAD)
    packet.write_uint32(client.map.map_id)
    if client.map.type == MapType.BASE_ZONE:
        packet.write_byte(1)
    else:
        packet.write_byte(0)
    packet.write_int32(12)
    if client.map.type == MapType.BATTLE_ZONE:
        packet.write_byte(2)
        packet.write_byte(1)
    else:
        packet.write_byte(0)
        packet.write_byte(0)
    packet.write_int32(2068355300)
    packet.write_int32(2068445300)
    if client.map.type == MapType.BATTLE_ZONE:
        packet.write_byte(4)
    else:
        packet.write_byte(0)
    packet.write_byte(0x0D)
    packet.write_byte(0x00)
    await client.send(packet)

    if client.map.type == MapType.BATTLE_ZONE:
        index = 1
        for uid, unit in client.units.items():
            unit.x = client.player.x
            unit.y = client.player.y
            index += 1
            p2 = SGPacket(100 * max(1, len(client.units)))
            p2.write_header(0x18)
            p2.write_uint16(unit.data.iid)
            p2.write_byte(index & 0xFF)
            p2.write_byte(0)
            p2.write_string(unit.db.custom_name)
            p2.write_string(client.player.name)
            p2.write_uint16(1635)
            p2.write_uint16(10090)
            p2.write_uint16(0)
            p2.write_byte(0x30)
            p2.write_uint16(0x1C2)
            p2.write_uint16(0x100)
            p2.write_byte(9)
            p2.write_uint32(0)
            p2.write_uint16(0x58)
            p2.write_uint16(0x195)
            p2.write_uint16(0xC8)
            p2.write_uint16(0x58)
            p2.write_uint16(0x195)
            p2.write_uint16(0xC8)
            p2.write_byte(1)
            p2.write_byte(6)
            p2.write_uint32(0)
            p2.write_byte(9)
            p2.write_uint16(0)
            p2.write_byte(6)
            p2.write_byte(2)
            p2.write_byte(1)
            p2.write_uint16(0x2B)
            p2.write_byte(0)
            p2.write_uint16(2)
            p2.write_uint16(0x6E)
            p2.write_uint16(3)
            p2.write_uint32(uid)
            p2.write_uint32(13)
            p2.write_uint32(13)
            p2.write_uint16(unit.db.hp)
            p2.write_int16(unit.x)
            p2.write_int16(unit.y)
            p2.write_uint32(0)
            await client.send(p2)
        p3 = SGPacket(10)
        p3.write_header(0x43)
        p3.write_uint16(0)
        await client.send(p3)
        p4 = SGPacket(10 * max(1, len(client.units)))
        p4.write_byte(len(client.units) & 0xFF)
        for uid in client.units:
            p4.write_uint32(uid)
        await client.send(p4)
        p5 = SGPacket(10)
        p5.write_header(0x3E)
        p5.write_uint16(0)
        await client.send(p5)


async def send_player_leave(c: "GClient") -> None:
    packet = SGPacket(44)
    packet.write_header(GC.SM_PLAYER_LEAVE)
    packet.write_uint32(c.id)
    packet.write_uint32(0)
    if c.map:
        await c.map.send_all(packet)


async def send_shop_information(c: "GClient") -> None:
    assert dl.shop_data is not None
    packet = SGPacket(1024)
    packet.write_header(GC.SM_SHOP_RESPONSE)
    packet.write_byte(0x40)
    units = dl.shop_data.shop_units
    for i in range(len(units)):
        packet.write_int32(i)
        if i == 0:
            packet.write_byte(len(units))
            packet.write_byte(1)
        u = dl.units.get(units[i].name)
        if u:
            packet.write_byte(u.influence)
            packet.write_byte(u.influence)
        else:
            packet.write_byte(0)
            packet.write_byte(0)
        packet.write_string(units[i].name)
        packet.write_int32(units[i].money)
        packet.write_int32(units[i].ore)
        packet.write_int32(units[i].silicon)
        packet.write_int32(units[i].uranium)
        packet.write_byte(units[i].sulfur & 0xFF)
    packet.write_uint32(len(c.units))
    for uid in c.units:
        packet.write_uint32(uid)
        packet.write_uint64(0)
        packet.write_uint64(0)
        packet.write_uint32(0)
        packet.write_uint32(2)
        packet.write_uint64(0)
        packet.write_uint64(0)
    packet.write_byte(0)
    await c.send(packet)


async def send_player_names(client: "GClient") -> None:
    n = len(client.map.players) if client.map else 0
    packet = SGPacket(28 + n * 13)
    packet.write_header(GC.CSM_PLAYER_NAME)
    packet.write_byte(0)
    packet.write_int16(n)
    if client.map:
        for _, s in client.map.players.items():
            packet.write_string(s.player.name)
            packet.w_skip(2)
    await client.send(packet)


async def send_player_names_battle(client: "GClient") -> None:
    n = len(client.map.players) if client.map else 0
    packet = SGPacket(28 + n * 15)
    packet.write_header(GC.SM_PLAYER_NAME_BATTLE)
    packet.write_byte(n & 0xFF)
    if client.map:
        for _, s in client.map.players.items():
            packet.write_string(s.player.name)
            packet.write_int16(12)
            packet.write_int16(-1)
            packet.w_skip(2)
    await client.send(packet)


async def send_player_stats(c: "GClient") -> None:
    packet = SGPacket(77)
    packet.write_header(GC.SM_PLAYER_STATS)
    packet.write_uint32(c.id)
    packet.write_uint32(12)
    packet.write_uint32(12)
    packet.write_byte(9)
    packet.write_uint32(0)
    packet.write_int32(c.player.money)
    packet.write_int32(c.player.ore)
    packet.write_int32(c.player.silicon)
    packet.write_int32(c.player.uranium)
    packet.write_byte(c.player.sulfur & 0xFF)
    packet.write_int32(6)
    packet.write_byte(c.player.tactics)
    packet.write_byte(c.player.clout)
    packet.write_byte(c.player.education)
    packet.write_byte(c.player.mech_apt)
    packet.write_bytes(
        bytes(
            [
                0x30,
                0x00,
                0x00,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0xFF,
                0xFF,
                0x00,
                0x01,
                0x00,
                0x00,
                0x01,
                0x19,
                0x00,
            ]
        )
    )
    await c.send(packet)


async def send_unit_stats(c: "GClient", unit: Unit) -> None:
    packet = SGPacket(100)
    packet.write_header(GC.SM_UNIT_STAT)
    packet.write_byte(4)
    unit.write_to_packet(packet)
    await c.send(packet)


async def send_new_unit(c: "GClient", unit: Unit) -> None:
    packet = SGPacket(110)
    packet.write_header(GC.SM_UNIT_STAT)
    packet.write_byte(2)
    unit.write_to_packet(packet)
    await c.send(packet)


async def send_remove_unit(c: "GClient", unit_id: int) -> None:
    packet = SGPacket(20)
    packet.write_header(GC.SM_UNIT_STAT)
    packet.write_byte(3)
    packet.write_uint32(unit_id)
    packet.write_byte(0)
    await c.send(packet)


async def send_new_units_map(c: "GClient", units: dict) -> None:
    packet = SGPacket(10 + len(units) * 100)
    packet.write_header(GC.SM_UNIT_STAT)
    packet.write_byte(1)
    packet.write_byte(len(units) & 0xFF)
    for _, unit in units.items():
        unit.write_to_packet(packet)
    await c.send(packet)


async def send_unit_inventory(c: "GClient", unit: Unit) -> None:
    packet = SGPacket(20 + len(unit.db.items) * 2)
    packet.write_header(GC.SM_INVENTORY_UPDATE)
    packet.write_uint32(unit.id)
    i = packet.index
    packet.write_byte(0)
    mi = 0
    for it in unit.db.items:
        if it is not None:
            packet.write_uint16(it.id)
            mi += 1
    packet.buffer[i] = mi & 0xFF
    packet.write_byte(0)
    await c.send(packet)


async def send_player_inventory(c: "GClient") -> None:
    packet = SGPacket(20 + len(c.player.items) * 2)
    packet.write_header(GC.SM_INVENTORY_UPDATE)
    packet.write_uint32(c.id)
    packet.write_byte(len(c.player.items) & 0xFF)
    for _, item in c.player.items.items():
        if item is not None:
            packet.write_uint16(item.id)
    packet.write_byte(0)
    await c.send(packet)


def profile_info(c: "GClient", p: Player) -> SGPacket:
    packet = SGPacket(200)
    packet.write_header(GC.SM_PROFILE)
    if p is not c.player:
        packet.write_byte(1)
        packet.write_string(p.name)
        packet.write_byte(p.avatar)
        packet.write_int32(0)
        packet.write_int16(-1)
    else:
        packet.write_byte(0)
    packet.write_int16(0)
    for i in range(4):
        div = p.divisions[i]
        packet.write_byte(div.level)
        if div.rank:
            packet.write_string(div.rank)
        else:
            rd = dl.ranks.get(div.level)
            if rd:
                if i == 0:
                    packet.write_string(rd.infantry)
                elif i == 1:
                    packet.write_string(rd.mobile)
                elif i == 2:
                    packet.write_string(rd.aviation)
                else:
                    packet.write_string(rd.organic)
            else:
                packet.write_string("")
        packet.write_byte(0x0C)
        packet.write_byte(1)
        packet.write_uint32(div.xp)
        packet.write_uint32(div.total_xp())
    packet.write_byte(p.reincarnation)
    packet.write_uint32(p.prestige)
    packet.write_uint32(p.honor)
    packet.write_uint32(p.total_honor())
    packet.write_byte(0)
    packet.write_uint16(p.record_won)
    packet.write_uint16(p.record_lost)
    if p is c.player:
        packet.write_byte(p.tactics)
        packet.write_byte(p.clout)
        packet.write_byte(p.education)
        packet.write_byte(p.mech_apt)
        packet.write_uint16(p.points)
    else:
        packet.write_byte(0)
        packet.write_int16(0)
    packet.write_string("")
    packet.write_byte(0)
    return packet
