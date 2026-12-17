"""Asynchronous client for the stock Art Matrix settings page."""

import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser

from aiohttp import ClientError, ClientSession, ClientTimeout
from yarl import URL

_MAX_BYTES = 128 * 1024
_UNITS = {"hours": 3600, "minutes": 60, "seconds": 1}
_PLUGIN_ID = re.compile(r"[a-zA-Z0-9_-]+")


class ArtMatrixError(Exception):
    """A request failed or its outcome is uncertain."""


class InvalidResponse(ArtMatrixError):
    """The board returned an unexpected response."""


class DeviceBusy(ArtMatrixError):
    """The board refused to restart during installation."""


@dataclass(frozen=True, slots=True)
class Settings:
    """Settings visible in the web UI, with duration in seconds."""

    brightness: int
    ambient: bool | None
    interval: int | None
    firmware: str | None


@dataclass(frozen=True, slots=True)
class Plugin:
    """An installed plugin and its configured rotation membership."""

    name: str
    enabled: bool


class _SettingsParser(HTMLParser):
    """Extract stock fields without running scripts or loading subresources."""

    def __init__(self) -> None:
        super().__init__()
        self.valid_title = False
        self.brightness = ""
        self.ambient: bool | None = None
        self.delay = ""
        self.units: list[str] = []
        self.in_units = False
        self.next_is_version = False
        self.firmware: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        fields = dict(attrs)
        element = fields.get("id")
        if tag == "div" and element == "brightness":
            self.brightness = fields.get("data-value") or ""
        elif tag == "input" and element == "ambient_leds":
            self.ambient = {"True": True, "False": False}.get(
                fields.get("data-value") or ""
            )
        elif tag == "input" and element == "delay_value":
            self.delay = fields.get("value") or ""
        elif tag == "select":
            self.in_units = element == "delay_unit"
        elif tag == "option" and self.in_units and "selected" in fields:
            self.units.append(fields.get("value") or "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self.in_units = False
        if tag == "small":
            self.next_is_version = False

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if self.lasttag == "title" and text == "Art Matrix Configuration":
            self.valid_title = True
        elif self.lasttag == "label" and text == "Firmware":
            self.next_is_version = True
        elif self.lasttag == "small" and self.next_is_version and text:
            self.firmware = text
            self.next_is_version = False

    def parse(self, html: str) -> Settings:
        # Phew can close the connection without sending a content length.
        if not html.rstrip().endswith("</script>"):
            raise InvalidResponse("Incomplete settings page")
        self.feed(html)
        self.close()
        if (
            not self.valid_title
            or not re.fullmatch(r"[0-9]{1,3}", self.brightness)
            or int(self.brightness) > 100
        ):
            raise InvalidResponse("Unrecognized settings page")
        interval = None
        if (
            len(self.units) == 1
            and self.units[0] in _UNITS
            and re.fullmatch(r"[1-9][0-9]{0,8}", self.delay)
        ):
            interval = int(self.delay) * _UNITS[self.units[0]]
        return Settings(int(self.brightness), self.ambient, interval, self.firmware)


def _plugin_ids(value: object) -> list[str]:
    if not isinstance(value, list) or not all(
        isinstance(item, str) and _PLUGIN_ID.fullmatch(item) for item in value
    ):
        raise InvalidResponse("Invalid plugin list")
    return value


class ArtMatrixClient:
    """Use the caller's session for local HTTP requests without redirects."""

    def __init__(self, session: ClientSession, host: str) -> None:
        self._session = session
        self.url = URL.build(scheme="http", host=host, path="/")

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
        form: dict[str, str] | None = None,
        status: int = 200,
    ) -> str:
        try:
            async with self._session.request(
                method,
                self.url.with_path(path),
                params=params,
                data=form,
                timeout=ClientTimeout(total=5),
                allow_redirects=False,
            ) as response:
                if response.status == 409 and path == "/reboot":
                    raise DeviceBusy("Installation in progress")
                if response.status != status:
                    raise InvalidResponse(
                        f"Unexpected HTTP {response.status} for {path}"
                    )
                body = bytearray()
                async for chunk in response.content.iter_chunked(8192):
                    if len(body) + len(chunk) > _MAX_BYTES:
                        raise InvalidResponse("Response too large")
                    body.extend(chunk)
                return body.decode()
        except (ClientError, TimeoutError) as err:
            raise ArtMatrixError(f"Request to {path} failed") from err
        except UnicodeDecodeError as err:
            raise InvalidResponse("Invalid response encoding") from err

    async def settings(self) -> Settings:
        """Read the settings the device exposes."""
        return _SettingsParser().parse(await self._request("GET", "/"))

    async def plugins(self) -> dict[str, Plugin]:
        """Read installed plugins, including disabled entries without manifests."""
        body = await self._request("GET", "/plugins.json")
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError) as err:
            raise InvalidResponse("Invalid inventory JSON") from err
        if not isinstance(payload, dict):
            raise InvalidResponse("Invalid inventory")
        plugins = _plugin_ids(payload.get("plugins"))
        disabled = set(_plugin_ids(payload.get("disabled")))
        names = payload.get("names", {})
        if len(set(plugins)) != len(plugins) or not isinstance(names, dict):
            raise InvalidResponse("Invalid plugin metadata")
        result = {}
        for key in plugins:
            name = names.get(key)
            result[key] = Plugin(
                name if isinstance(name, str) and name.strip() else key,
                key not in disabled,
            )
        return result

    async def set_brightness(self, percent: int) -> None:
        """Set brightness as a device percentage."""
        if type(percent) is not int or not 0 <= percent <= 100:
            raise ValueError("Expected a percentage from 0 to 100")
        await self._request(
            "POST", "/brightness", params={"value": str(percent)}, status=204
        )

    async def set_ambient(self, enabled: bool) -> None:
        """Update the independent rear LED preference."""
        if (
            await self._request(
                "POST", "/ambient_leds", form={"value": str(enabled).lower()}
            )
            != "OK"
        ):
            raise InvalidResponse("Ambient change was not acknowledged")

    async def set_interval(self, seconds: int) -> None:
        """Choose the largest exact unit supported by the form."""
        if type(seconds) is not int or seconds < 1:
            raise ValueError("Expected a positive number of seconds")
        for unit, scale in _UNITS.items():
            if seconds % scale == 0:
                await self._request(
                    "POST",
                    "/reorder",
                    form={"delay_value": str(seconds // scale), "delay_unit": unit},
                    status=204,
                )
                return

    async def set_plugin(self, key: str, enabled: bool) -> None:
        """Change one plugin's rotation membership."""
        if not _PLUGIN_ID.fullmatch(key):
            raise ValueError("Invalid plugin ID")
        params = {"plugin": key, "state": str(enabled).lower()}
        if await self._request("POST", "/active", params=params) != "OK":
            raise InvalidResponse("Plugin change was not acknowledged")

    async def restart(self) -> None:
        """Request a single scheduled restart."""
        if 'id="rebooting"' not in await self._request(
            "POST", "/reboot", form={"confirm": "1"}
        ):
            raise InvalidResponse("Restart was not acknowledged")
