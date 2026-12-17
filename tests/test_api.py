"""Stock HTTP protocol contracts."""

import asyncio
from unittest.mock import patch

import aiohttp
import pytest
from custom_components.artmatrix.api import (
    ArtMatrixClient,
    ArtMatrixError,
    DeviceBusy,
    InvalidResponse,
    Plugin,
    Settings,
)

from .fixtures import BASE, HOST, INVENTORY, page


@pytest.fixture
async def client(aioclient_mock):
    async with aioclient_mock.create_session(asyncio.get_running_loop()) as session:
        yield ArtMatrixClient(session, HOST)


@pytest.mark.parametrize(
    ("unit", "seconds"), [("seconds", 5), ("minutes", 300), ("hours", 18000)]
)
async def test_settings(client, aioclient_mock, unit, seconds):
    aioclient_mock.get(BASE + "/", text=page(0, False, unit=unit))
    assert await client.settings() == Settings(0, False, seconds, "v1.0.0")


async def test_optional_fields(client, aioclient_mock):
    aioclient_mock.get(
        BASE + "/", text=page(1, "true", 0).replace("Firmware", "Unknown")
    )
    assert await client.settings() == Settings(1, None, None, None)


@pytest.mark.parametrize(
    "body",
    [
        page(101),
        page(-1),
        page("1.3"),
        page("3" * 4800),
        page()[:-9],
        page().replace("Art Matrix Configuration", "Provisioning"),
        "x" * 131073,
    ],
)
async def test_reject_unknown_or_incomplete_page(client, aioclient_mock, body):
    aioclient_mock.get(BASE + "/", text=body)
    with pytest.raises(InvalidResponse):
        await client.settings()


async def test_plugins(client, aioclient_mock):
    aioclient_mock.get(BASE + "/plugins.json", json=INVENTORY)
    assert await client.plugins() == {
        "stars": Plugin("Star Field", True),
        "ocean": Plugin("Ocean", False),
        "3d_pipes": Plugin("3d_pipes", True),
    }


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"plugins": []},
        dict(INVENTORY, disabled="ocean"),
        dict(INVENTORY, plugins=[42]),
        dict(INVENTORY, plugins=["stars", "stars"]),
        dict(INVENTORY, plugins=["../settings"]),
    ],
)
async def test_invalid_inventory(client, aioclient_mock, payload):
    aioclient_mock.get(BASE + "/plugins.json", json=payload)
    with pytest.raises(InvalidResponse):
        await client.plugins()


@pytest.mark.parametrize(
    ("method", "args", "path", "form", "status", "body"),
    [
        ("set_brightness", (0,), "/brightness?value=0", None, 204, ""),
        ("set_ambient", (False,), "/ambient_leds", {"value": "false"}, 200, "OK"),
        (
            "set_plugin",
            ("stars", True),
            "/active?plugin=stars&state=true",
            None,
            200,
            "OK",
        ),
        (
            "set_interval",
            (90,),
            "/reorder",
            {"delay_value": "90", "delay_unit": "seconds"},
            204,
            "",
        ),
        (
            "set_interval",
            (300,),
            "/reorder",
            {"delay_value": "5", "delay_unit": "minutes"},
            204,
            "",
        ),
        (
            "set_interval",
            (7200,),
            "/reorder",
            {"delay_value": "2", "delay_unit": "hours"},
            204,
            "",
        ),
        ("restart", (), "/reboot", {"confirm": "1"}, 200, '<section id="rebooting">'),
    ],
)
async def test_write_contract(
    client, aioclient_mock, method, args, path, form, status, body
):
    aioclient_mock.post(BASE + path, status=status, text=body)
    await getattr(client, method)(*args)
    [(verb, url, data, _)] = aioclient_mock.mock_calls
    assert (verb, str(url), data) == ("POST", BASE + path, form)


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("set_brightness", (101,)),
        ("set_brightness", (-1,)),
        ("set_plugin", ("bad&id", True)),
        ("set_interval", (0,)),
    ],
)
async def test_invalid_arguments_do_not_write(client, aioclient_mock, method, args):
    with pytest.raises(ValueError):
        await getattr(client, method)(*args)
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    ("response", "error"),
    [
        ({"status": 409}, DeviceBusy),
        ({"status": 302}, InvalidResponse),
        ({"exc": TimeoutError}, ArtMatrixError),
        ({"exc": aiohttp.ClientConnectionError}, ArtMatrixError),
    ],
)
async def test_restart_never_replays(client, aioclient_mock, response, error):
    aioclient_mock.post(BASE + "/reboot", **response)
    with patch.object(
        aiohttp.ClientSession,
        "request",
        autospec=True,
        side_effect=aiohttp.ClientSession.request,
    ) as request:
        with pytest.raises(error):
            await client.restart()
        assert request.call_args.kwargs["allow_redirects"] is False
        assert request.call_args.kwargs["timeout"].total == 5
    assert aioclient_mock.call_count == 1


async def test_wrong_success_body(client, aioclient_mock):
    aioclient_mock.post(BASE + "/ambient_leds", text="error")
    with pytest.raises(InvalidResponse):
        await client.set_ambient(True)
