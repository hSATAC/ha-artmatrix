"""Control behavior against simulated stock settings."""

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError

from .fixtures import BASE, call, entity_id, page


def posts(mock):
    return [
        (str(url.relative()), form)
        for method, url, form, _ in mock.mock_calls
        if method == "POST"
    ]


async def test_noop_controls(hass, board, aioclient_mock):
    await call(hass, board, "display", "turn_on")
    await call(hass, board, "display", "turn_on", brightness=154)
    await call(hass, board, "ambient_leds", "turn_on")
    await call(hass, board, "rotation_interval", "set_value", value=300)
    assert posts(aioclient_mock) == []


@pytest.mark.parametrize("level,percent", [(1, 1), (128, 50), (255, 100)])
async def test_brightness(hass, board, aioclient_mock, level, percent):
    aioclient_mock.clear_requests()
    aioclient_mock.post(BASE + "/brightness", status=204)
    aioclient_mock.get(BASE + "/", text=page(percent))
    await call(hass, board, "display", "turn_on", brightness=level)
    assert posts(aioclient_mock) == [(f"/brightness?value={percent}", None)]
    assert hass.states.get(entity_id(hass, board, "display")).attributes[
        "brightness"
    ] == round(percent * 255 / 100)


async def test_off_preserves_brightness_across_reload(hass, board, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(0))
    aioclient_mock.post(BASE + "/brightness", status=204)
    await call(hass, board, "display", "turn_off")
    assert hass.states.get(entity_id(hass, board, "ambient_leds")).state == "on"
    assert posts(aioclient_mock) == [("/brightness?value=0", None)]
    await hass.config_entries.async_reload(board.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(60))
    aioclient_mock.post(BASE + "/brightness", status=204)
    await call(hass, board, "display", "turn_on")
    assert posts(aioclient_mock) == [("/brightness?value=60", None)]


@pytest.mark.parametrize("off", [True, False])
async def test_slider_burst(hass, board, aioclient_mock, off):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(0 if off else 100))
    aioclient_mock.post(BASE + "/brightness", status=204)
    commands = [
        call(hass, board, "display", "turn_on", brightness=b) for b in [23, 51, 255]
    ]
    if off:
        commands.append(call(hass, board, "display", "turn_off"))
    await asyncio.gather(*commands)
    assert posts(aioclient_mock) == [(f"/brightness?value={0 if off else 100}", None)]


async def test_ambient_only(hass, board, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.post(BASE + "/ambient_leds", text="OK")
    aioclient_mock.get(BASE + "/", text=page(60, False))
    await call(hass, board, "ambient_leds", "turn_off")
    assert posts(aioclient_mock) == [("/ambient_leds", {"value": "false"})]
    assert hass.states.get(entity_id(hass, board, "ambient_leds")).state == "off"


async def test_interval_only(hass, board, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.post(BASE + "/reorder", status=204)
    aioclient_mock.get(BASE + "/", text=page(value=90, unit="seconds"))
    await call(hass, board, "rotation_interval", "set_value", value=90)
    assert posts(aioclient_mock) == [
        ("/reorder", {"delay_value": "90", "delay_unit": "seconds"})
    ]
    assert (
        float(hass.states.get(entity_id(hass, board, "rotation_interval")).state) == 90
    )


async def test_write_timeout_reads_back_without_replay(hass, board, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.post(BASE + "/ambient_leds", exc=TimeoutError)
    aioclient_mock.get(BASE + "/", text=page(60, False))
    with pytest.raises(HomeAssistantError):
        await call(hass, board, "ambient_leds", "turn_off")
    assert len(posts(aioclient_mock)) == 1
    assert hass.states.get(entity_id(hass, board, "ambient_leds")).state == "off"


async def test_restart_busy(hass, board, aioclient_mock):
    aioclient_mock.post(BASE + "/reboot", status=409)
    with pytest.raises(HomeAssistantError) as error:
        await call(hass, board, "restart", "press")
    assert error.value.translation_key == "busy"
    assert len(posts(aioclient_mock)) == 1


@pytest.mark.parametrize("timed_out", [False, True])
async def test_restart_once_after_save(hass, board, aioclient_mock, timed_out):
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        BASE + "/reboot",
        text='<section id="rebooting">',
        exc=TimeoutError if timed_out else None,
    )
    aioclient_mock.post(BASE + "/brightness", status=204)
    aioclient_mock.get(BASE + "/", text=page(0))
    await call(hass, board, "display", "turn_off")
    with patch("custom_components.artmatrix.coordinator.sleep") as sleep:
        if timed_out:
            with pytest.raises(HomeAssistantError) as error:
                await call(hass, board, "restart", "press")
            assert error.value.translation_key == "restart_uncertain"
        else:
            await call(hass, board, "restart", "press")
    assert sleep.await_args_list[0].args[0] > 1.8
    assert sleep.await_args_list[1].args[0] >= 2
    assert posts(aioclient_mock) == [
        ("/brightness?value=0", None),
        ("/reboot", {"confirm": "1"}),
    ]
    assert aioclient_mock.mock_calls[-1][0] == "GET"


async def test_cold_start_off_uses_low_preset(hass, entry, aioclient_mock):
    aioclient_mock.get(BASE + "/", text=page(0))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(30))
    aioclient_mock.post(BASE + "/brightness", status=204)
    await call(hass, entry, "display", "turn_on")
    assert posts(aioclient_mock) == [("/brightness?value=30", None)]


async def test_unload_cancels_queued_brightness(hass, board, aioclient_mock):
    request = asyncio.create_task(board.runtime_data.async_brightness(77))
    await asyncio.sleep(0)
    assert await hass.config_entries.async_unload(board.entry_id)
    await request
    assert not posts(aioclient_mock)


async def test_restart_rejects_duplicate(hass, board, aioclient_mock):
    aioclient_mock.post(BASE + "/reboot", text='<section id="rebooting">')
    started = asyncio.Event()
    release = asyncio.Event()

    async def pause(seconds):
        started.set()
        await release.wait()

    with patch("custom_components.artmatrix.coordinator.sleep", pause):
        first = asyncio.create_task(board.runtime_data.async_restart())
        await asyncio.wait_for(started.wait(), 1)
        try:
            with pytest.raises(HomeAssistantError) as err:
                await board.runtime_data.async_restart()
            assert err.value.translation_key == "restarting"
        finally:
            release.set()
            await first
    assert len(posts(aioclient_mock)) == 1


async def test_external_edit_prevents_stale_write(hass, board, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE + "/", text=page(60, False))
    with patch(
        "custom_components.artmatrix.coordinator.monotonic", return_value=float("inf")
    ):
        await call(hass, board, "ambient_leds", "turn_off")
    assert not posts(aioclient_mock)
    assert hass.states.get(entity_id(hass, board, "ambient_leds")).state == "off"


async def test_fractional_interval_rejected(hass, board, aioclient_mock):
    with pytest.raises(HomeAssistantError):
        await call(hass, board, "rotation_interval", "set_value", value=1.5)
    assert not posts(aioclient_mock)


async def test_reboot_after_unconfirmed_write_is_blocked(hass, board, aioclient_mock):
    aioclient_mock.clear_requests()
    aioclient_mock.post(BASE + "/ambient_leds", text="OK")
    aioclient_mock.get(BASE + "/", exc=TimeoutError)
    with pytest.raises(HomeAssistantError):
        await call(hass, board, "ambient_leds", "turn_off")
    with pytest.raises(HomeAssistantError):
        await board.runtime_data.async_restart()
    assert posts(aioclient_mock) == [("/ambient_leds", {"value": "false"})]
