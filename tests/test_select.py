"""The display light and its presets share one confirmed brightness."""

import asyncio

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .fixtures import BASE, call, entity_id, page

PRESET = "brightness_preset"
OPTIONS = ["off", "low", "medium", "full"]


async def poll_level(board, mock, level):
    mock.clear_requests()
    mock.get(BASE + "/", text=page(level))
    await board.runtime_data.async_refresh()
    assert mock.call_count == 1


def mock_change(mock, level):
    mock.clear_requests()
    mock.post(BASE + "/brightness", status=204)
    mock.get(BASE + "/", text=page(level))


def assert_single_change(mock, level):
    assert [(method, str(url.relative())) for method, url, *_ in mock.mock_calls] == [
        ("POST", f"/brightness?value={level}"),
        ("GET", "/"),
    ]


async def test_slider_keeps_custom_brightness(hass, board, aioclient_mock):
    preset = entity_id(hass, board, PRESET)
    assert hass.states.get(preset).attributes["options"] == OPTIONS
    mock_change(aioclient_mock, 50)
    await call(hass, board, "display", "turn_on", brightness_pct=50)
    state = hass.states.get(preset)
    assert state.state == "custom"
    assert state.attributes["options"] == ["off", "low", "custom", "medium", "full"]
    assert (
        hass.states.get(entity_id(hass, board, "display")).attributes["brightness"]
        == 128
    )
    await call(hass, board, PRESET, "select_option", option="custom")
    assert_single_change(aioclient_mock, 50)


@pytest.mark.parametrize(
    ("option", "level"), [("off", 0), ("low", 30), ("medium", 60), ("full", 100)]
)
async def test_preset_sets_display_once(hass, board, aioclient_mock, option, level):
    await poll_level(board, aioclient_mock, 50)
    mock_change(aioclient_mock, level)
    await call(hass, board, PRESET, "select_option", option=option)
    state = hass.states.get(entity_id(hass, board, PRESET))
    assert state.state == option
    assert state.attributes["options"] == OPTIONS
    display = hass.states.get(entity_id(hass, board, "display"))
    assert display.state == ("on" if level else "off")
    if level:
        assert display.attributes["brightness"] == round(level * 255 / 100)
    await call(hass, board, PRESET, "select_option", option=option)
    assert_single_change(aioclient_mock, level)


async def test_custom_unavailable_as_a_target_at_fixed_level(
    hass, board, aioclient_mock
):
    aioclient_mock.clear_requests()
    with pytest.raises(ServiceValidationError):
        await call(hass, board, PRESET, "select_option", option="custom")
    assert not aioclient_mock.mock_calls


@pytest.mark.parametrize(
    ("level", "service", "target"),
    [
        (1, "select_previous", 0),
        (50, "select_previous", 30),
        (50, "select_next", 60),
        (99, "select_next", 100),
    ],
)
async def test_step_from_custom_brightness(
    hass, board, aioclient_mock, level, service, target
):
    await poll_level(board, aioclient_mock, level)
    assert hass.states.get(entity_id(hass, board, PRESET)).state == "custom"
    mock_change(aioclient_mock, target)
    await call(hass, board, PRESET, service)
    assert_single_change(aioclient_mock, target)


async def test_preset_off_restores_custom_level_via_light(hass, board, aioclient_mock):
    await poll_level(board, aioclient_mock, 50)
    mock_change(aioclient_mock, 0)
    await call(hass, board, PRESET, "select_option", option="off")
    mock_change(aioclient_mock, 50)
    await call(hass, board, "display", "turn_on")
    assert_single_change(aioclient_mock, 50)
    assert hass.states.get(entity_id(hass, board, PRESET)).state == "custom"


async def test_preset_supersedes_pending_slider(hass, board, aioclient_mock):
    mock_change(aioclient_mock, 30)
    await asyncio.gather(
        call(hass, board, "display", "turn_on", brightness_pct=50),
        call(hass, board, PRESET, "select_option", option="low"),
    )
    assert_single_change(aioclient_mock, 30)


async def test_preset_tracks_readback_after_mismatch(hass, board, aioclient_mock):
    mock_change(aioclient_mock, 59)
    with pytest.raises(HomeAssistantError) as error:
        await call(hass, board, PRESET, "select_option", option="full")
    assert error.value.translation_key == "cannot_confirm"
    assert hass.states.get(entity_id(hass, board, PRESET)).state == "custom"
    assert aioclient_mock.call_count == 2
