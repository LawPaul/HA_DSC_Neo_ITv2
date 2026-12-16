"""Coordinator shutdown on Home Assistant stop."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.const import EVENT_HOMEASSISTANT_STOP

from custom_components.dsc_neo_itv2.coordinator import DscNeoCoordinator
from custom_components.dsc_neo_itv2.dsc_itv2.session import ConnectionSettings


def _fake_server() -> MagicMock:
    async def _connections():
        await asyncio.Event().wait()  # no panel ever connects
        yield  # pragma: no cover

    server = MagicMock()
    server.port = 3072
    server.start = AsyncMock()
    server.stop = AsyncMock()
    server.connections = _connections
    return server


async def test_hass_stop_event_stops_coordinator_on_loop(hass, mock_config_entry):
    """The stop listener must run on the event loop, not an executor thread.

    It used to be a plain lambda calling ``hass.async_create_task``; HA ran
    it in a worker thread and raised a thread-safety RuntimeError.
    """
    mock_config_entry.add_to_hass(hass)
    server = _fake_server()
    with patch(
        "custom_components.dsc_neo_itv2.coordinator.ITv2Server",
        return_value=server,
    ):
        coordinator = DscNeoCoordinator(
            hass=hass,
            entry_id=mock_config_entry.entry_id,
            settings=ConnectionSettings(),
            host="127.0.0.1",
            port=3072,
        )
        await coordinator.async_start()

    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()

    server.stop.assert_awaited_once()
    assert coordinator._server is None
    assert coordinator._stop_event_unsub is None
    assert not coordinator._tasks


async def test_stop_is_bounded_when_a_task_ignores_cancel(hass, mock_config_entry):
    """A task stuck in cleanup must not block shutdown or skip server.stop()."""
    mock_config_entry.add_to_hass(hass)
    server = _fake_server()
    release = asyncio.Event()

    async def _stubborn():
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                continue  # swallow cancellation

    with patch(
        "custom_components.dsc_neo_itv2.coordinator.ITv2Server",
        return_value=server,
    ), patch(
        "custom_components.dsc_neo_itv2.coordinator.STOP_TASKS_TIMEOUT", 0.1,
    ):
        coordinator = DscNeoCoordinator(
            hass=hass,
            entry_id=mock_config_entry.entry_id,
            settings=ConnectionSettings(),
            host="127.0.0.1",
            port=3072,
        )
        await coordinator.async_start()
        coordinator._spawn(_stubborn(), name="stubborn")
        async with asyncio.timeout(2):
            await coordinator.async_stop()

    server.stop.assert_awaited_once()
    release.set()
    await hass.async_block_till_done()
