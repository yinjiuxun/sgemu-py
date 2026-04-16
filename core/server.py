"""Async TCP server helper (port of Core/Server.go)."""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional

log = logging.getLogger(__name__)


class AsyncTCPServer:
    """Binds and accepts connections; calls handler(reader, writer)."""

    def __init__(
        self,
        name: str,
        host: str,
        port: int,
        on_client: Callable[[asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]],
    ) -> None:
        self.name = name
        self.host = host
        self.port = port
        self.on_client = on_client
        self._server: Optional[asyncio.AbstractServer] = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._accept, self.host, self.port)
        for s in self._server.sockets or []:
            log.info("%s listening on %s", self.name, s.getsockname())

    async def _accept(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            writer.transport.set_write_buffer_limits(high=256 * 1024)
        except Exception:
            pass
        try:
            await self.on_client(reader, writer)
        except (ConnectionError, asyncio.CancelledError):
            pass
        except Exception:
            log.exception("Client handler error")
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def close(self) -> None:
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
