"""Protocol-layer tests: pure functions over bytes, no Home Assistant."""

from __future__ import annotations

import importlib.util

import pytest


def pytest_collection_modifyitems(items) -> None:
    """Tag everything in this directory with the ``protocol`` marker."""
    for item in items:
        item.add_marker(pytest.mark.protocol)


if importlib.util.find_spec("pytest_socket") is None:  # pragma: no cover

    @pytest.fixture
    def socket_enabled():
        """No-op stand-in for pytest-socket's fixture.

        The Home Assistant test harness installs pytest-socket and blocks
        sockets by default; tests that open a loopback server request
        ``socket_enabled`` to lift that. Without the harness, sockets are
        already allowed, so this fixture does nothing.
        """
        yield
