"""Unit add/remove on player (port of GameServer/PlayerActions.go)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from data import data_loader as dl
from data.models import Unit, UnitDB, add_unit_to_player

from . import send_packets as sp

if TYPE_CHECKING:
    from .client import GClient


async def remove_unit(c: "GClient", unit_id: int) -> bool:
    unit = c.units.get(unit_id)
    if not unit:
        return False
    del c.units[unit_id]
    if unit.db.dbid in c.player.units_data:
        del c.player.units_data[unit.db.dbid]
    await sp.send_remove_unit(c, unit_id)
    return True


async def add_unit(c: "GClient", unit_name: str, custom_name: str) -> Optional[Unit]:
    udb = add_unit_to_player(c.player, unit_name)
    if udb is None:
        return None
    udb.custom_name = custom_name
    uid, ok = c.server.idg.next_id()
    if not ok:
        return None
    ud = dl.units.get(udb.name)
    if not ud:
        return None
    unit = Unit(udb, uid, c.player, ud, 0, 0)
    c.units[uid] = unit
    await sp.send_new_unit(c, unit)
    await sp.send_unit_inventory(c, unit)
    return unit
