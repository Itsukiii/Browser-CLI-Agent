"""Owned emulation setup must keep surface capture's view size stationary."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bca.lite.cli_session import configure_quiz_view


@pytest.mark.parametrize(("dpr", "zoom", "native"), [(1.5, 1, 1.5), (1.875, 1.25, 1.5), (2, 1, 2)])
def test_native_dpr_keeps_unit_input_scale(monkeypatch, dpr, zoom, native):
    measure = AsyncMock(return_value=SimpleNamespace(dpr=dpr, zoom=zoom))
    monkeypatch.setattr("bca.core.browser.geometry.measure_geometry", measure)
    session = SimpleNamespace(send=AsyncMock())
    assert asyncio.run(configure_quiz_view(session)) == native
    measure.assert_awaited_once_with(session)
    session.send.assert_awaited_once_with(
        "Emulation.setDeviceMetricsOverride",
        {
            "width": 960,
            "height": 640,
            "deviceScaleFactor": 0,
            "mobile": False,
        },
    )


def test_initial_geometry_failure_does_not_mutate_view(monkeypatch):
    monkeypatch.setattr(
        "bca.core.browser.geometry.measure_geometry", AsyncMock(side_effect=RuntimeError("lost"))
    )
    session = SimpleNamespace(send=AsyncMock())
    with pytest.raises(RuntimeError, match="lost"):
        asyncio.run(configure_quiz_view(session))
    session.send.assert_not_awaited()
