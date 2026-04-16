"""config.xml loading (port of SG/Config.go)."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

CONFIG_PATH = "./config.xml"
RPC_KEY = b"RpcKeyRpcKeyRpcKeyRpcKeyRpcKey"


@dataclass
class LoginServerConfig:
    ip: str
    wanip: str
    port: int


@dataclass
class GameServerConfig:
    ip: str
    wanip: str
    port: int


@dataclass
class RPCConfig:
    ip: str
    wanip: str
    port: int


@dataclass
class ConfigData:
    ls: LoginServerConfig
    gs: GameServerConfig
    rpc: RPCConfig


_config: Optional[ConfigData] = None


def _el_text(parent: ET.Element, tag: str, default: str = "") -> str:
    node = parent.find(tag)
    if node is not None and node.text:
        return node.text.strip()
    return default


def _el_int(parent: ET.Element, tag: str, default: int = 0) -> int:
    t = _el_text(parent, tag)
    return int(t) if t else default


def create_default_config(path: str | Path) -> None:
    path = Path(path)
    cfg = ConfigData(
        ls=LoginServerConfig("127.0.0.1", "127.0.0.1", 3000),
        gs=GameServerConfig("127.0.0.1", "127.0.0.1", 13010),
        rpc=RPCConfig("127.0.0.1", "127.0.0.1", 1234),
    )
    root = ET.Element("Config")
    for name, section in (
        ("LoginServer", cfg.ls),
        ("GameServer", cfg.gs),
        ("RPC", cfg.rpc),
    ):
        el = ET.SubElement(root, name)
        ET.SubElement(el, "IP").text = section.ip
        ET.SubElement(el, "WANIP").text = section.wanip
        ET.SubElement(el, "Port").text = str(section.port)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="\t")
    path.parent.mkdir(parents=True, exist_ok=True)
    tree.write(path, encoding="utf-8", xml_declaration=False)


def read_config(path: str | Path | None = None) -> ConfigData:
    global _config
    p = Path(path or CONFIG_PATH)
    if not p.exists():
        create_default_config(p)
    tree = ET.parse(p)
    root = tree.getroot()
    ls_el = root.find("LoginServer")
    gs_el = root.find("GameServer")
    rpc_el = root.find("RPC")
    if ls_el is None or gs_el is None or rpc_el is None:
        raise ValueError("Invalid config.xml: missing sections")
    _config = ConfigData(
        ls=LoginServerConfig(
            _el_text(ls_el, "IP", "127.0.0.1"),
            _el_text(ls_el, "WANIP", "127.0.0.1"),
            _el_int(ls_el, "Port", 3000),
        ),
        gs=GameServerConfig(
            _el_text(gs_el, "IP", "127.0.0.1"),
            _el_text(gs_el, "WANIP", "127.0.0.1"),
            _el_int(gs_el, "Port", 13010),
        ),
        rpc=RPCConfig(
            _el_text(rpc_el, "IP", "127.0.0.1"),
            _el_text(rpc_el, "WANIP", "127.0.0.1"),
            _el_int(rpc_el, "Port", 1234),
        ),
    )
    return _config


def get_config() -> ConfigData:
    if _config is None:
        return read_config()
    return _config


def game_server_addr_str(cfg: Optional[ConfigData] = None) -> str:
    """GSAddr in Go uses LSConfig.WANIP + GSConfig.Port."""
    c = cfg or get_config()
    return f"{c.ls.wanip}:{c.gs.port}"


def login_server_addr_str(cfg: Optional[ConfigData] = None) -> str:
    c = cfg or get_config()
    return f"{c.ls.wanip}:{c.ls.port}"
