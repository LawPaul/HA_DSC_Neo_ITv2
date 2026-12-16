"""ITv2Server lifecycle over a real loopback socket."""

from __future__ import annotations

import asyncio
import time

from custom_components.dsc_neo_itv2.dsc_itv2.server import ITv2Server
from custom_components.dsc_neo_itv2.dsc_itv2.session import ConnectionSettings


async def test_stop_with_connected_panel_does_not_hang(socket_enabled):
    """stop() must close live connections before Server.wait_closed().

    Since Python 3.12, wait_closed() waits for every accepted client
    socket. Waiting before closing them deadlocked HA shutdown whenever
    the panel was connected.
    """
    server = ITv2Server(ConnectionSettings(), host="127.0.0.1", port=0)
    await server.start()
    reader, writer = await asyncio.open_connection("127.0.0.1", server.port)
    try:
        # Let the server accept the socket and start its pump.
        for _ in range(50):
            if server._connections:
                break
            await asyncio.sleep(0.01)
        assert server._connections

        started = time.monotonic()
        async with asyncio.timeout(3):
            await server.stop()
        assert time.monotonic() - started < 2
        assert not server.is_running
        assert not server._connections

        # The "panel" side sees its socket closed.
        async with asyncio.timeout(2):
            while await reader.read(4096):
                pass
    finally:
        writer.close()


async def test_stop_without_connections(socket_enabled):
    server = ITv2Server(ConnectionSettings(), host="127.0.0.1", port=0)
    await server.start()
    async with asyncio.timeout(3):
        await server.stop()
    # A second stop is a no-op.
    await server.stop()
