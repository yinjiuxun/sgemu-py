"""Integration tests for login server welcome and CSM_WELCOME response."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data.login_queue import LoginQueue
from login_server.server import LoginServer
from sg.config import ConfigData, GameServerConfig, LoginServerConfig, RPCConfig
from sg.sg_packet import build_length_prefix


async def _read_one_frame(reader: asyncio.StreamReader) -> bytes:
    hdr = await reader.readexactly(3)
    assert hdr[0] == 0xAA
    ln = int.from_bytes(hdr[1:3], "big")
    rest = await reader.readexactly(ln)
    return hdr + rest


def test_welcome_packet() -> None:
    async def run() -> None:
        cfg = ConfigData(
            ls=LoginServerConfig("127.0.0.1", "127.0.0.1", 0),
            gs=GameServerConfig("127.0.0.1", "127.0.0.1", 13010),
            rpc=RPCConfig("127.0.0.1", "127.0.0.1", 1234),
        )
        srv = LoginServer(cfg, LoginQueue())
        await srv.start()
        assert srv._server is not None and srv._server.sockets
        port = srv._server.sockets[0].getsockname()[1]
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            try:
                data = await reader.read(256)
                assert data[0] == 0xAA
                assert data[3] == 0x7E
                assert b"SERVER CONNECTED" in data
            finally:
                writer.close()
                await writer.wait_closed()
        finally:
            await srv.close()

    asyncio.run(run())


def test_welcome_opcode_response() -> None:
    async def run() -> None:
        cfg = ConfigData(
            ls=LoginServerConfig("127.0.0.1", "127.0.0.1", 0),
            gs=GameServerConfig("127.0.0.1", "127.0.0.1", 13010),
            rpc=RPCConfig("127.0.0.1", "127.0.0.1", 1234),
        )
        srv = LoginServer(cfg, LoginQueue())
        await srv.start()
        assert srv._server is not None and srv._server.sockets
        port = srv._server.sockets[0].getsockname()[1]
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            try:
                await _read_one_frame(reader)
                writer.write(build_length_prefix(bytes([0x00])))
                await writer.drain()
                resp = await _read_one_frame(reader)
                payload = resp[3:]
                assert payload[0] == 0x00
                # After opcode, byte [1] is cipher slot from write_header; uint16s follow.
                assert int.from_bytes(payload[2:4], "big") == 46381
                assert int.from_bytes(payload[4:6], "big") == 168
            finally:
                writer.close()
                await writer.wait_closed()
        finally:
            await srv.close()

    asyncio.run(run())
