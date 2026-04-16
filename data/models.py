"""User/Player/Unit models and Mongo operations (port of Data/*.go)."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from enum import IntEnum
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from . import database as db

if TYPE_CHECKING:
    from sg.sg_packet import SGPacket

log = logging.getLogger(__name__)


class DType(IntEnum):
    INFANTRY = 0
    MOBILE = 1
    AVIATION = 2
    ORGANIC = 3
    OTHER = 4


TAKEN_USER = "This username is already taken."
TAKEN_EMAIL = "This email is already in use."
OK = "New user has been created!"
BAD_USER = "This user is not exist!"
BAD_PASSWORD = "Your password is invalid"
LOGIN_OK = "Good, now wait for the next rev :]"


@dataclass
class User:
    id: str
    user: str
    email: str
    password: str  # MD5 hex


@dataclass
class Division:
    type: DType
    level: int
    rank: str
    xp: int

    def influence(self, player: "Player") -> int:
        return (player.clout // 2) + self.level

    def total_xp(self) -> int:
        level3 = self.level * self.level * self.level
        if self.level >= 49:
            return int((1.5 * float(level3)) * float(self.level - 45))
        return 6 * level3


@dataclass
class Item:
    dbid: str
    id: int
    _data: Any = None

    def data(self):
        from . import data_loader as dl

        if self._data is None:
            self._data = dl.items[self.id]
        return self._data


def create_item(item_id: int) -> Item:
    return Item(db.new_id(), item_id, None)


@dataclass
class UnitDB:
    dbid: str
    level: int
    hp: int
    xp: int
    kills: int
    custom_name: str
    name: str
    items: List[Optional[Item]]


@dataclass
class Unit:
    db: UnitDB
    id: int
    owner: "Player"
    data: Any  # UnitData
    x: int
    y: int

    def total_xp(self) -> int:
        n = self.db.level + 1
        return n * n

    def max_weight(self) -> int:
        return int(float(self.data.max_weight) * (1.0 + (float(self.owner.mech_apt) / 120.0)))

    def write_to_packet(self, packet: "SGPacket") -> None:
        u = self.db
        d = self.data
        packet.write_uint32(self.id)
        packet.write_uint16(d.iid)
        packet.write_uint16(5)
        packet.write_uint32(u.xp)
        packet.write_int32(0)
        packet.write_uint32(self.total_xp())
        packet.write_byte(u.level)
        packet.write_byte(0)
        packet.write_byte(0)
        packet.write_uint16(u.hp)
        packet.write_uint16(d.health)
        packet.write_uint16(self.max_weight())
        packet.write_uint16(8)
        packet.write_uint16(0x48)
        packet.write_uint16(8)
        packet.write_uint16(d.unit_weight)
        packet.write_uint16(0x30)
        packet.write_uint16(0x12C)
        packet.write_byte(1)
        packet.write_uint16(d.armor)
        packet.write_uint16(0)
        packet.write_uint16(100)
        packet.write_uint16(0x62)
        packet.write_uint16(0x168)
        packet.write_uint16(0xC8)
        packet.write_uint16(0x62)
        packet.write_uint16(0x168)
        packet.write_uint16(0xC8)
        packet.write_uint64(0x9000006)
        packet.write_uint16(u.kills)
        packet.write_string(u.custom_name)
        packet.write_string(u.name)


@dataclass
class Player:
    id: str
    user_id: str
    name: str
    faction: int = 0
    avatar: int = 0
    tactics: int = 0
    clout: int = 0
    education: int = 0
    mech_apt: int = 0
    points: int = 0
    divisions: List[Division] = field(default_factory=list)
    record_won: int = 0
    record_lost: int = 0
    prestige: int = 0
    honor: int = 0
    money: int = 0
    ore: int = 0
    silicon: int = 0
    uranium: int = 0
    sulfur: int = 0
    reincarnation: int = 0
    map_id: int = 100106
    x: int = 0
    y: int = 0
    units_data: Dict[str, UnitDB] = field(default_factory=dict)
    items: Dict[str, Item] = field(default_factory=dict)

    def max_units(self) -> int:
        return 48 + (self.tactics // 20)

    def total_honor(self) -> int:
        return 200


def new_player() -> Player:
    p = Player(id="", user_id="", name="")
    p.divisions = [
        Division(DType.INFANTRY, 1, "", 0),
        Division(DType.MOBILE, 1, "", 0),
        Division(DType.AVIATION, 1, "", 0),
        Division(DType.ORGANIC, 1, "", 0),
    ]
    p.map_id = 100106
    return p


def create_unit(unit_name: str) -> Optional[UnitDB]:
    from . import data_loader as dl

    unit = dl.units.get(unit_name)
    if unit is None:
        return None
    items: List[Optional[Item]] = [None] * 9
    bitems = dl.binds.get(unit.uid)
    if bitems:
        for bind in bitems.binds:
            pitems = dl.items_by_group.get(bind.id, [])
            chosen = None
            for it in pitems:
                if it.tl == 2 and "Gold" not in it.name:
                    chosen = it
                    break
            if chosen is not None and 0 <= chosen.group_type < 9:
                items[chosen.group_type] = create_item(chosen.id)
    return UnitDB(
        dbid=db.new_id(),
        level=1,
        hp=unit.health,
        xp=0,
        kills=0,
        custom_name=unit_name,
        name=unit_name,
        items=items,
    )


def check_user(user: str, email: str, password: str) -> Tuple[int, str]:
    c = db.users_collection
    if c is None:
        raise RuntimeError("DB not initialized")
    if c.count_documents({"user": user.lower()}):
        return -1, TAKEN_USER
    if c.count_documents({"email": email.lower()}):
        return -2, TAKEN_EMAIL
    return 1, OK


def register_user(u: User) -> bool:
    c = db.users_collection
    if c is None:
        raise RuntimeError("DB not initialized")
    code, _ = check_user(u.user, u.email, u.password)
    if code != 1:
        return False
    h = hashlib.md5(u.password.encode()).hexdigest()
    doc = {
        "_id": u.id,
        "user": u.user.lower(),
        "email": u.email.lower(),
        "password": h,
    }
    c.insert_one(doc)
    return True


def login(user: str, password: str) -> Tuple[int, str, str]:
    c = db.users_collection
    if c is None:
        raise RuntimeError("DB not initialized")
    doc = c.find_one({"user": user.lower()})
    if not doc:
        return -3, BAD_USER, ""
    h = hashlib.md5(password.encode()).hexdigest()
    if doc.get("password") != h:
        return -4, BAD_PASSWORD, ""
    return 0, LOGIN_OK, str(doc["_id"])


def _unitdb_to_doc(ud: UnitDB) -> Dict[str, Any]:
    item_list = []
    for it in ud.items:
        if it is None:
            item_list.append(None)
        else:
            item_list.append({"dbid": it.dbid, "id": it.id})
    return {
        "dbid": ud.dbid,
        "level": ud.level,
        "hp": ud.hp,
        "xp": ud.xp,
        "kills": ud.kills,
        "custom_name": ud.custom_name,
        "name": ud.name,
        "items": item_list,
    }


def _unitdb_from_doc(d: Dict[str, Any]) -> UnitDB:
    items: List[Optional[Item]] = []
    for ent in d.get("items", []):
        if ent is None:
            items.append(None)
        else:
            items.append(Item(ent["dbid"], int(ent["id"]), None))
    while len(items) < 9:
        items.append(None)
    items = items[:9]
    return UnitDB(
        dbid=d["dbid"],
        level=int(d["level"]),
        hp=int(d["hp"]),
        xp=int(d["xp"]),
        kills=int(d["kills"]),
        custom_name=d.get("custom_name", ""),
        name=d.get("name", ""),
        items=items,
    )


def _player_to_doc(p: Player) -> Dict[str, Any]:
    divs = []
    for d in p.divisions:
        divs.append(
            {
                "type": int(d.type),
                "level": d.level,
                "rank": d.rank,
                "xp": d.xp,
            }
        )
    ud = {k: _unitdb_to_doc(v) for k, v in p.units_data.items()}
    it = {k: {"dbid": v.dbid, "id": v.id} for k, v in p.items.items()}
    return {
        "_id": p.id,
        "userid": p.user_id,
        "name": p.name,
        "faction": p.faction,
        "avatar": p.avatar,
        "tactics": p.tactics,
        "clout": p.clout,
        "education": p.education,
        "mechapt": p.mech_apt,
        "points": p.points,
        "divisions": divs,
        "recordwon": p.record_won,
        "recordlost": p.record_lost,
        "prestige": p.prestige,
        "honor": p.honor,
        "money": p.money,
        "ore": p.ore,
        "silicon": p.silicon,
        "uranium": p.uranium,
        "sulfur": p.sulfur,
        "reincarnation": p.reincarnation,
        "mapid": p.map_id,
        "x": p.x,
        "y": p.y,
        "unitsdata": ud,
        "items": it,
    }


def _player_from_doc(d: Dict[str, Any]) -> Player:
    d = dict(d)
    d["_id"] = str(d.get("_id", ""))
    divs = []
    for x in d.get("divisions", []):
        divs.append(
            Division(
                DType(int(x["type"])),
                int(x["level"]),
                x.get("rank", ""),
                int(x.get("xp", 0)),
            )
        )
    while len(divs) < 4:
        divs.append(Division(DType(len(divs)), 1, "", 0))
    ud: Dict[str, UnitDB] = {}
    for k, v in d.get("unitsdata", {}).items():
        ud[k] = _unitdb_from_doc(v)
    items: Dict[str, Item] = {}
    for k, v in d.get("items", {}).items():
        items[k] = Item(v["dbid"], int(v["id"]), None)
    return Player(
        id=str(d["_id"]),
        user_id=d.get("userid", ""),
        name=d.get("name", ""),
        faction=int(d.get("faction", 0)),
        avatar=int(d.get("avatar", 0)),
        tactics=int(d.get("tactics", 0)),
        clout=int(d.get("clout", 0)),
        education=int(d.get("education", 0)),
        mech_apt=int(d.get("mechapt", 0)),
        points=int(d.get("points", 0)),
        divisions=divs[:4],
        record_won=int(d.get("recordwon", 0)),
        record_lost=int(d.get("recordlost", 0)),
        prestige=int(d.get("prestige", 0)),
        honor=int(d.get("honor", 0)),
        money=int(d.get("money", 0)),
        ore=int(d.get("ore", 0)),
        silicon=int(d.get("silicon", 0)),
        uranium=int(d.get("uranium", 0)),
        sulfur=int(d.get("sulfur", 0)),
        reincarnation=int(d.get("reincarnation", 0)),
        map_id=int(d.get("mapid", 100106)),
        x=int(d.get("x", 0)),
        y=int(d.get("y", 0)),
        units_data=ud,
        items=items,
    )


def register_player(player: Player) -> None:
    c = db.players_collection
    if c is None:
        raise RuntimeError("DB not initialized")
    c.insert_one(_player_to_doc(player))


def get_player_by_user_id(uid: str) -> Player:
    c = db.players_collection
    if c is None:
        raise RuntimeError("DB not initialized")
    doc = c.find_one({"userid": uid})
    if not doc:
        raise KeyError(uid)
    return _player_from_doc(doc)


def save_player(player: Player) -> None:
    c = db.players_collection
    if c is None:
        raise RuntimeError("DB not initialized")
    c.replace_one({"_id": player.id}, _player_to_doc(player), upsert=True)


def set_default_stats(p: Player) -> None:
    p.points = 0
    p.money = 300000
    for name in ("Shade", "Pegasus-Mk9", "RCShade"):
        u = create_unit(name)
        if u is None:
            raise RuntimeError(f"No such unit {name}")
        p.units_data[u.dbid] = u


def add_unit_to_player(p: Player, unit_name: str) -> Optional[UnitDB]:
    u = create_unit(unit_name)
    if u is None:
        return None
    p.units_data[u.dbid] = u
    return u
