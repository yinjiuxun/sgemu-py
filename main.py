#!/usr/bin/env python3
"""SGEmu Python — single-process login + game servers."""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data import database as db
from data.data_loader import load_data
from data.login_queue import LoginQueue
from game_server.server import GameServer
from login_server.server import LoginServer
from sg.config import read_config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("main")


async def main() -> None:
    cfg = read_config(str(ROOT / "config.xml"))
    db.initialize_database()
    db.create_database()
    bin_dir = ROOT / "bin"
    if not bin_dir.is_dir():
        bin_dir = ROOT.parent / "bin"
    load_data(str(bin_dir))
    login_queue = LoginQueue()
    game_server = GameServer(cfg, login_queue)
    login_server = LoginServer(cfg, login_queue)
    await game_server.start()
    await login_server.start()
    log.info("SGEmu running: login %s:%s game %s:%s", cfg.ls.ip, cfg.ls.port, cfg.gs.ip, cfg.gs.port)
    try:
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        pass
    finally:
        await login_server.close()
        await game_server.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
