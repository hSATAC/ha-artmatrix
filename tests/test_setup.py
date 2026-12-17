"""Config flows, registration, availability and privacy."""

import json
import logging
from unittest.mock import AsyncMock, patch

import aiohttp
import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .fixtures import BASE, FIXED_KEYS, HOST, entity_id, page


async def setup_host(hass, host):
    return await hass.config_entries.flow.async_init(
        "artmatrix", context={"source": SOURCE_USER}, data={"host": host}
    )


async def test_setup_and_duplicate(hass, enable_custom_integrations, aioclient_mock):
    aioclient_mock.get(BASE + "/", text=page())
    result = await setup_host(hass, " MATRIX.TEST. ")
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.data == {"host": HOST}
    assert entry.unique_id is None
    assert entry.state is ConfigEntryState.LOADED
    assert (await setup_host(hass, HOST))["reason"] == "already_configured"
    assert all(
        method == "GET" and url.path == "/"
        for method, url, *_ in aioclient_mock.mock_calls
    )


@pytest.mark.parametrize(
    "host",
    [
        "",
        "user@matrix.test",
        "https://matrix.test",
        "matrix.test:123",
        "matrix.test/path",
        "bad host",
        "999.2.0.1",
    ],
)
async def test_invalid_host(hass, enable_custom_integrations, aioclient_mock, host):
    result = await setup_host(hass, host)
    assert result["errors"] == {"host": "invalid_host"}
    assert not aioclient_mock.mock_calls


@pytest.mark.parametrize(
    ("response", "error"),
    [({"exc": TimeoutError}, "cannot_connect"), ({"text": "setup"}, "invalid_device")],
)
async def test_connection_errors(
    hass, enable_custom_integrations, aioclient_mock, response, error
):
    aioclient_mock.get(BASE + "/", **response)
    result = await setup_host(hass, HOST)
    assert result["errors"] == {"base": error}


async def test_fixed_entities_and_diagnostics(hass, board, aioclient_mock):
    from custom_components.artmatrix.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    registry = er.async_get(hass)
    entities = er.async_entries_for_config_entry(registry, board.entry_id)
    assert {e.domain for e in entities} == {
        "switch",
        "button",
        "number",
        "light",
        "select",
    }
    assert len(entities) == len(FIXED_KEYS)
    device = dr.async_get(hass).async_get(entities[0].device_id)
    assert ("artmatrix", board.entry_id) in device.identifiers
    assert device.sw_version == "v1.0.0"
    assert device.configuration_url == BASE + "/"
    assert {e.device_id for e in entities} == {device.id}
    diagnostics = await async_get_config_entry_diagnostics(hass, board)
    assert diagnostics["firmware"] == "v1.0.0"
    for private in [HOST, board.entry_id, device.id, "<script>"]:
        assert private not in json.dumps(diagnostics)
    assert aioclient_mock.call_count == 1


async def test_reconfigure_multiple_boards(hass, board, aioclient_mock):
    display = entity_id(hass, board, "display")
    preset = entity_id(hass, board, "brightness_preset")
    aioclient_mock.get("http://other.test/", text=page(100))
    other = (await setup_host(hass, "other.test"))["result"]
    await hass.async_block_till_done()
    assert (
        hass.states.get(entity_id(hass, other, "display")).attributes["brightness"]
        == 255
    )
    assert hass.states.get(display).attributes["brightness"] == 153
    assert hass.states.get(preset).state == "medium"
    assert hass.states.get(entity_id(hass, other, "brightness_preset")).state == "full"
    form = await board.start_reconfigure_flow(hass)
    duplicate = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"host": "other.test"}
    )
    assert duplicate["reason"] == "already_configured"
    aioclient_mock.get("http://192.0.2.4/", text=page(0))
    form = await board.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"host": "192.0.2.4"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entity_id(hass, board, "display") == display
    assert entity_id(hass, board, "brightness_preset") == preset
    assert hass.states.get(preset).state == "off"
    assert hass.states.get(display).state == "off"
    assert hass.states.get(entity_id(hass, other, "display")).state == "on"
    assert await hass.config_entries.async_unload(board.entry_id)
    assert board.state is ConfigEntryState.NOT_LOADED


async def test_retry_setup(hass, entry, aioclient_mock):
    aioclient_mock.get(BASE + "/", exc=TimeoutError)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize("failure", [TimeoutError, aiohttp.ServerDisconnectedError])
async def test_poll_recovers_before_publishing_unavailable(
    hass, board, aioclient_mock, failure, caplog
):
    aioclient_mock.clear_requests()
    response = aioclient_mock.request("get", BASE + "/", text=page(0))
    response.side_effect = AsyncMock(side_effect=[failure("private-data"), response])
    caplog.set_level(logging.DEBUG, logger="custom_components.artmatrix.coordinator")
    display = entity_id(hass, board, "display")
    states = []
    remove = board.runtime_data.async_add_listener(
        lambda: states.append(hass.states.get(display).state)
    )
    try:
        with patch("custom_components.artmatrix.coordinator.sleep") as pause:
            await board.runtime_data.async_refresh()
    finally:
        remove()
    assert states == ["off"]
    pause.assert_awaited_once_with(1)
    assert [method for method, *_ in aioclient_mock.mock_calls] == ["GET", "GET"]
    assert "Error fetching artmatrix data" not in caplog.text
    assert failure.__name__ in caplog.text
    assert "GET / succeeded on retry" in caplog.text
    assert "private-data" not in caplog.text


@pytest.mark.parametrize(
    ("response", "reason", "attempts"),
    [
        ({"exc": TimeoutError("private-data")}, "TimeoutError", 2),
        (
            {"exc": aiohttp.ServerDisconnectedError("private-data")},
            "ServerDisconnectedError",
            2,
        ),
        ({"text": "private-data"}, "InvalidResponse", 1),
    ],
)
async def test_poll_failure_reports_cause_once_and_backs_off(
    hass, board, aioclient_mock, caplog, response, reason, attempts
):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", **response)
    caplog.clear()
    with patch("custom_components.artmatrix.coordinator.sleep"):
        await board.runtime_data.async_refresh()
        assert aioclient_mock.call_count == attempts
        assert hass.states.get(entity_id(hass, board, "display")).state == "unavailable"
        assert board.runtime_data.last_exception.retry_after == 5
        await board.runtime_data.async_refresh()
    assert board.runtime_data.last_exception.retry_after == 10
    assert [method for method, *_ in aioclient_mock.mock_calls] == ["GET"] * (
        attempts + 1
    )
    errors = [r.message for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert "GET / " in errors[0]
    assert reason in errors[0]
    assert "private-data" not in caplog.text
    assert HOST not in errors[0]


async def test_unload_during_poll_retry_cancels_second_get(hass, board, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", exc=TimeoutError)

    async def unload(_seconds):
        assert await hass.config_entries.async_unload(board.entry_id)

    with patch("custom_components.artmatrix.coordinator.sleep", unload):
        await board.runtime_data.async_refresh()
    assert board.state is ConfigEntryState.NOT_LOADED
    assert aioclient_mock.call_count == 1


async def test_recover_and_partial_settings(hass, board, aioclient_mock):
    restart = entity_id(hass, board, "restart")
    assert hass.states.get(restart).state == "unknown"
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", exc=TimeoutError)
    await board.runtime_data.async_refresh()
    for key in FIXED_KEYS:
        assert hass.states.get(entity_id(hass, board, key)).state == "unavailable"
    assert all(method == "GET" for method, *_ in aioclient_mock.mock_calls)
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(100, "missing", unit="invalid"))
    await board.runtime_data.async_refresh()
    assert hass.states.get(restart).state == "unknown"
    assert all(method == "GET" for method, *_ in aioclient_mock.mock_calls)
    assert hass.states.get(entity_id(hass, board, "display")).state == "on"
    assert hass.states.get(entity_id(hass, board, "brightness_preset")).state == "full"
    for key in ("ambient_leds", "rotation_interval"):
        assert hass.states.get(entity_id(hass, board, key)).state == "unavailable"
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(0, False, 2, "hours"))
    await board.runtime_data.async_refresh()
    assert hass.states.get(entity_id(hass, board, "display")).state == "off"
    assert hass.states.get(entity_id(hass, board, "ambient_leds")).state == "off"
    assert (
        float(hass.states.get(entity_id(hass, board, "rotation_interval")).state)
        == 7200
    )


def test_translation_parity():
    from pathlib import Path
    from string import Formatter

    def fields(value):
        if isinstance(value, dict):
            return {k: fields(v) for k, v in value.items()}
        assert value.strip()
        return {name for _, name, _, _ in Formatter().parse(value) if name}

    translations = (
        Path(__file__).parents[1] / "custom_components/artmatrix/translations"
    )
    assert fields(json.loads((translations / "en.json").read_text())) == fields(
        json.loads((translations / "zh-Hant.json").read_text())
    )


async def test_diagnostics_ignore_unexpected_firmware_text(hass, board, aioclient_mock):
    from custom_components.artmatrix.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page().replace("v1.0.0", HOST))
    await board.runtime_data.async_refresh()
    assert HOST not in json.dumps(await async_get_config_entry_diagnostics(hass, board))


async def test_diagnostics_before_first_success(hass, entry, aioclient_mock):
    from custom_components.artmatrix.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    aioclient_mock.get(BASE + "/", exc=TimeoutError)
    await hass.config_entries.async_setup(entry.entry_id)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["available"] is False
    assert aioclient_mock.call_count == 1


async def test_polling_stops_on_unload(hass, board, aioclient_mock):
    from datetime import timedelta

    from homeassistant.util import dt as dt_util

    try:
        from pytest_homeassistant.common import async_fire_time_changed
    except ImportError:
        from pytest_homeassistant_custom_component.common import async_fire_time_changed

    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(0))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=20))
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 0
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert hass.states.get(entity_id(hass, board, "display")).state == "off"
    await hass.config_entries.async_unload(board.entry_id)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=62))
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
