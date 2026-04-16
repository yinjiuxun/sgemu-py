"""Load static game XML (port of Data/DataLoader.go)."""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .models import DType

log = logging.getLogger(__name__)

# Registries (filled by load_data)
units: Dict[str, "UnitData"] = {}
divisions_map: Dict[str, DType] = {
    "Infantry": DType.INFANTRY,
    "Mobile": DType.MOBILE,
    "Aviation": DType.AVIATION,
    "Organic": DType.ORGANIC,
    "Other": DType.OTHER,
    "": DType.OTHER,
}
ranks: Dict[int, "RankData"] = {}
items: Dict[int, "ItemData"] = {}
items_by_group: Dict[int, List["ItemData"]] = {}
binds: Dict[str, "BindingGroup"] = {}
shop_data: Optional["ShopData"] = None


@dataclass
class RankData:
    level: int
    infantry: str
    mobile: str
    aviation: str
    organic: str
    unk: int


@dataclass
class UnitData:
    name: str
    uid: str
    iid: int
    gid: int
    influence: int
    space: int
    health: int
    armor: int
    view_range: float
    speed: float
    unit_type: str
    slots: int
    unit_weight: int
    max_weight: int
    view_type: str
    u1: int
    u2: int
    u3: int
    u4: int
    u5: int
    u6: int
    u7: int
    u8: int
    dtype: DType


@dataclass
class BindingData:
    uid: str
    id: int
    group_type: int
    unk: int
    unk2: int


@dataclass
class BindingGroup:
    uid: str
    binds: List[BindingData]


@dataclass
class ShopUnit:
    name: str
    money: int
    ore: int
    silicon: int
    uranium: int
    sulfur: int


@dataclass
class ShopData:
    shop_units: List[ShopUnit] = field(default_factory=list)


@dataclass
class ItemData:
    name: str
    group: str
    id: int
    gid: int
    tl: int
    weight: int
    space: int
    complexity: int
    energy_use: int
    energy_max: int
    damage: int
    range: float
    cd: float
    effectiveness: int
    health: int
    power: int
    armor: int
    item_type: int
    item_sub_type: int
    energy_drain: int
    unk1: int
    energy_type: int
    unk2: int
    unk3: int
    weapon_type: int
    view_range: float
    group_type: int
    complexity_max: int
    xp_bonus: int


def _i(el: ET.Element, name: str, default: int = 0) -> int:
    v = el.get(name)
    if v is None or v == "":
        return default
    try:
        return int(float(v))
    except ValueError:
        return default


def _f(el: ET.Element, name: str, default: float = 0.0) -> float:
    v = el.get(name)
    if v is None or v == "":
        return default
    try:
        return float(v)
    except ValueError:
        return default


def _s(el: ET.Element, name: str, default: str = "") -> str:
    return el.get(name) or default


def load_units(path: Path) -> None:
    global units
    tree = ET.parse(path)
    root = tree.getroot()
    for group in root.findall("UnitGroup"):
        div_name = _s(group, "Division", "Other")
        d = divisions_map.get(div_name, DType.OTHER)
        for u in group.findall("Unit"):
            ud = UnitData(
                name=_s(u, "Name"),
                uid=_s(u, "UID"),
                iid=_i(u, "IID"),
                gid=_i(u, "GID"),
                influence=_i(u, "Influence"),
                space=_i(u, "Space"),
                health=_i(u, "Health"),
                armor=_i(u, "Armor"),
                view_range=_f(u, "ViewRange"),
                speed=_f(u, "Speed"),
                unit_type=_s(u, "UnitType"),
                slots=_i(u, "Slots"),
                unit_weight=_i(u, "UnitWeight"),
                max_weight=_i(u, "Max_Weight"),
                view_type=_s(u, "ViewType"),
                u1=_i(u, "U1"),
                u2=_i(u, "U2"),
                u3=_i(u, "U3"),
                u4=_i(u, "U4"),
                u5=int(_f(u, "U5")),
                u6=_i(u, "U6"),
                u7=_i(u, "U7"),
                u8=_i(u, "U8"),
                dtype=DType(_i(u, "DType")),
            )
            units[ud.name] = ud


def load_items(path: Path) -> None:
    global items, items_by_group
    tree = ET.parse(path)
    root = tree.getroot()
    for ig in root.findall("ItemGroup"):
        gid = _i(ig, "GID")
        lst: List[ItemData] = []
        for it in ig.findall("Item"):
            item = ItemData(
                name=_s(it, "Name"),
                group=_s(it, "Group"),
                id=_i(it, "ID"),
                gid=_i(it, "GID"),
                tl=_i(it, "TL"),
                weight=_i(it, "Weight"),
                space=_i(it, "Space"),
                complexity=_i(it, "Complexity"),
                energy_use=_i(it, "EnergyUse"),
                energy_max=_i(it, "EnergyMax"),
                damage=_i(it, "Damage"),
                range=_f(it, "Range"),
                cd=_f(it, "CD"),
                effectiveness=_i(it, "Effectiveness"),
                health=_i(it, "Health"),
                power=_i(it, "Power"),
                armor=_i(it, "Armor"),
                item_type=_i(it, "ItemType"),
                item_sub_type=_i(it, "ItemSubType"),
                energy_drain=int(_f(it, "EnergyDrain")),
                unk1=int(_f(it, "Unk1")),
                energy_type=int(_f(it, "EnergyType")),
                unk2=int(_f(it, "Unk2")),
                unk3=int(_f(it, "Unk3")),
                weapon_type=_i(it, "WeaponType"),
                view_range=_f(it, "ViewRange"),
                group_type=_i(it, "GroupType"),
                complexity_max=_i(it, "ComplexityMax"),
                xp_bonus=_i(it, "XpBonus"),
            )
            items[item.id] = item
            lst.append(item)
        items_by_group[gid] = lst


def load_ranks(path: Path) -> None:
    global ranks
    tree = ET.parse(path)
    root = tree.getroot()
    for r in root.findall("Rank"):
        rd = RankData(
            level=_i(r, "Level"),
            infantry=_s(r, "Infantry"),
            mobile=_s(r, "Mobile"),
            aviation=_s(r, "Aviation"),
            organic=_s(r, "Organic"),
            unk=_i(r, "Unk"),
        )
        ranks[rd.level] = rd


def load_shop(path: Path) -> None:
    global shop_data
    tree = ET.parse(path)
    root = tree.getroot()
    su: List[ShopUnit] = []
    for u in root.findall("Units/Unit"):
        name_el = u.find("Name")
        name = (name_el.text or "").strip() if name_el is not None else ""
        su.append(
            ShopUnit(
                name=name,
                money=_i_text(u, "Money"),
                ore=_i_text(u, "Ore"),
                silicon=_i_text(u, "Silicon"),
                uranium=_i_text(u, "Uranium"),
                sulfur=_i_text(u, "Sulfur"),
            )
        )
    shop_data = ShopData(shop_units=su)


def _i_text(parent: ET.Element, tag: str) -> int:
    el = parent.find(tag)
    if el is None or not el.text:
        return 0
    try:
        return int(el.text.strip())
    except ValueError:
        return 0


def load_binds(path: Path) -> None:
    global binds
    tree = ET.parse(path)
    root = tree.getroot()
    for bg in root.findall("BindGroup"):
        uid = _s(bg, "UID")
        binds_list: List[BindingData] = []
        for b in bg.findall("Bind"):
            binds_list.append(
                BindingData(
                    uid=_s(b, "UID"),
                    id=_i(b, "ID"),
                    group_type=_i(b, "GroupType"),
                    unk=int(_f(b, "Unk")),
                    unk2=int(_f(b, "Unk2")),
                )
            )
        binds[uid] = BindingGroup(uid=uid, binds=binds_list)


def load_data(bin_path: str = "./bin") -> None:
    """Load all XML files from bin_path."""
    base = Path(bin_path)
    log.info("Loading data from %s", base.resolve())
    load_items(base / "sg_items.xml")
    log.info("Loaded %d items", len(items))
    load_units(base / "sg_units.xml")
    log.info("Loaded %d units", len(units))
    load_ranks(base / "sg_ranks.xml")
    log.info("Loaded %d ranks", len(ranks))
    load_shop(base / "sg_shop.xml")
    log.info("Loaded %d shop units", len(shop_data.shop_units) if shop_data else 0)
    load_binds(base / "sg_binds.xml")
    log.info("Loaded %d bind groups", len(binds))
