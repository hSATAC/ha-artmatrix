"""Shared polling and serialized actions for a single Art Matrix."""

import asyncio
import logging
from asyncio import sleep
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from time import monotonic

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ArtMatrixClient,
    ArtMatrixError,
    DeviceBusy,
    InvalidResponse,
    Plugin,
    Settings,
)
from .const import CONF_PLUGINS, DOMAIN

type ArtMatrixEntry = ConfigEntry[ArtMatrixCoordinator]
_LOGGER = logging.getLogger(__name__)
POLL_SECONDS = 30
DEBOUNCE_SECONDS = 0.5
SAVE_SECONDS = 2.0


def _error(key: str) -> HomeAssistantError:
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


def _read_failure(err: ArtMatrixError) -> str:
    """Describe the failure without including addresses or response bodies."""
    if isinstance(err, InvalidResponse):
        return "InvalidResponse"
    return type(err.__cause__ or err).__name__


@dataclass(frozen=True, slots=True)
class BoardState:
    """Settings are required. Inventory can fail independently."""

    settings: Settings
    plugins: dict[str, Plugin] | None


class ArtMatrixCoordinator(DataUpdateCoordinator[BoardState]):
    """Keep all reads, settings changes and restarts ordered on the board."""

    config_entry: ArtMatrixEntry

    def __init__(
        self, hass: HomeAssistant, entry: ArtMatrixEntry, client: ArtMatrixClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=POLL_SECONDS),
            always_update=False,
        )
        self.client = client
        self.selected: tuple[str, ...] = tuple(entry.options.get(CONF_PLUGINS, ()))
        self._lock = asyncio.Lock()
        self._pending: asyncio.Event | None = None
        self._cancel_recovery: Callable[[], None] | None = None
        self._closing = False
        self.restarting = False
        self._read_at = 0.0
        self._save_until = 0.0
        self._retry = 5
        self.last_level = 30
        self.error: str | None = None

    async def async_shutdown(self) -> None:
        """Discard brightness changes that have not yet reached the board."""
        self._closing = True
        if self._pending:
            self._pending.set()
        self._cancel_pending_recovery()
        await super().async_shutdown()

    def _cancel_pending_recovery(self) -> None:
        if self._cancel_recovery:
            self._cancel_recovery()
            self._cancel_recovery = None

    async def _recover(self, _now: datetime) -> None:
        """Run one early poll unless a regular poll already took over."""
        self._cancel_recovery = None
        if not self._closing and not self.last_update_success:
            await self.async_refresh()

    async def _get[T](
        self, path: str, read: Callable[[], Awaitable[T]], *, retry_transport: bool
    ) -> T:
        """Retry only a transport failure while holding the board's I/O lock."""
        try:
            return await read()
        except ArtMatrixError as err:
            if not retry_transport or isinstance(err, InvalidResponse) or self._closing:
                raise
            _LOGGER.debug(
                "GET %s failed (%s), retrying once in one second",
                path,
                _read_failure(err),
            )
            await sleep(1)
            if self._closing:
                raise
        result = await read()
        _LOGGER.debug("GET %s succeeded on retry", path)
        return result

    async def _read_settings(self, *, retry_transport: bool) -> Settings:
        try:
            settings = await self._get(
                "/", self.client.settings, retry_transport=retry_transport
            )
        except ArtMatrixError as err:
            self.error = (
                "invalid_device"
                if isinstance(err, InvalidResponse)
                else "cannot_connect"
            )
            retry = self._retry
            self._retry = min(POLL_SECONDS, 2 * retry)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="settings_read_failed",
                translation_placeholders={"reason": _read_failure(err)},
                retry_after=retry,
            ) from None
        self._read_at = monotonic()
        self._retry = 5
        self.error = None
        if settings.brightness:
            self.last_level = settings.brightness
        return settings

    async def _inventory(
        self, *, retry_transport: bool = False
    ) -> dict[str, Plugin] | None:
        was_unavailable = self.data is not None and self.data.plugins is None
        try:
            plugins = await self._get(
                "/plugins.json",
                self.client.plugins,
                retry_transport=retry_transport and not was_unavailable,
            )
        except ArtMatrixError as err:
            if not was_unavailable:
                _LOGGER.warning(
                    "GET /plugins.json failed (%s). Plugin switches are unavailable",
                    _read_failure(err),
                )
            return None
        if was_unavailable:
            _LOGGER.info("Plugin inventory recovered")
        return plugins

    async def async_installed_plugins(self) -> dict[str, Plugin]:
        """Fetch all installed plugins when Configure is opened."""
        async with self._lock:
            return await self.client.plugins()

    async def _async_update_data(self) -> BoardState:
        async with self._lock:
            self._cancel_pending_recovery()
            # Setup and offline recovery already have a scheduled backoff.
            retry = (
                self.data is not None
                and self.last_update_success
                and not self.restarting
            )
            settings = await self._read_settings(retry_transport=retry)
            plugins = (
                await self._inventory(retry_transport=retry) if self.selected else None
            )
            return BoardState(settings, plugins)

    async def _refresh_locked(self) -> None:
        """Publish a confirmed change without recursively acquiring the I/O lock."""
        try:
            settings = await self._read_settings(retry_transport=True)
        except UpdateFailed as err:
            self.async_set_update_error(err)
            # async_set_update_error does not schedule UpdateFailed.retry_after.
            if (
                not self._closing
                and not self.config_entry.pref_disable_polling
                and err.retry_after is not None
            ):
                self._cancel_recovery = async_call_later(
                    self.hass, err.retry_after, self._recover
                )
            raise _error("cannot_confirm") from err
        self._publish_partial(replace(self.data, settings=settings))

    def _publish_partial(self, state: BoardState) -> None:
        """Update one resource without postponing the next full poll."""
        if self.data != state:
            self.data = state
            self.async_update_listeners()

    def _check_ready(self) -> None:
        if self.restarting or self._closing:
            raise _error("restarting")
        if not self.last_update_success:
            raise _error("cannot_connect")

    async def _write_once[T](
        self,
        command: Callable[[], Awaitable[None]],
        refresh: Callable[[], Awaitable[T]],
    ) -> T:
        """Wait for the next flash flush before any restart, even after a timeout."""
        if self._closing or not self.last_update_success:
            raise _error("cannot_connect")
        error = None
        try:
            await command()
        except ArtMatrixError as err:
            error = err
        self._save_until = monotonic() + SAVE_SECONDS
        result = await refresh()
        if error:
            raise _error("write_failed") from error
        return result

    async def _prepare_change(self) -> None:
        """Recheck availability after waiting for earlier commands."""
        if self._closing or not self.last_update_success:
            raise _error("cannot_connect")
        if monotonic() - self._read_at > 5:
            await self._refresh_locked()

    async def _change(
        self,
        current: Callable[[Settings], int | None],
        target: int,
        write: Callable[[], Awaitable[None]],
    ) -> None:
        """Compare in device units, send once and reconcile even on timeout."""
        if current(self.data.settings) is None:
            raise _error("invalid_device")
        if current(self.data.settings) == target:
            return
        await self._write_once(write, self._refresh_locked)
        if current(self.data.settings) != target:
            raise _error("cannot_confirm")

    async def async_brightness(self, level: int | None) -> None:
        """Coalesce an explicit slider burst. Off cancels a queued level."""
        self._check_ready()
        if self._pending:
            self._pending.set()
        pending = self._pending = asyncio.Event()
        async with self._lock:
            if pending.is_set() or self._closing:
                return
            if level:
                try:
                    async with asyncio.timeout(DEBOUNCE_SECONDS):
                        await pending.wait()
                        return
                except TimeoutError:
                    pass
            await self._prepare_change()
            # A newer level or Off can arrive while reading stale settings.
            if pending.is_set():
                return
            self._pending = None
            if level is None:
                level = self.data.settings.brightness or self.last_level
            target = level
            await self._change(
                lambda s: s.brightness,
                target,
                lambda: self.client.set_brightness(target),
            )

    async def async_ambient(self, enabled: bool) -> None:
        """Set the independent ambient preference."""
        self._check_ready()
        async with self._lock:
            await self._prepare_change()
            await self._change(
                lambda s: s.ambient, enabled, lambda: self.client.set_ambient(enabled)
            )

    async def async_interval(self, seconds: int) -> None:
        """Change the global dwell time."""
        self._check_ready()
        async with self._lock:
            await self._prepare_change()
            await self._change(
                lambda s: s.interval, seconds, lambda: self.client.set_interval(seconds)
            )

    async def _refresh_plugin(self, key: str) -> bool:
        """Update all switches from one inventory without fetching the settings page."""
        plugins = await self._inventory()
        self._publish_partial(replace(self.data, plugins=plugins))
        if plugins is None:
            raise _error("inventory_failed")
        if key not in plugins:
            raise _error("plugin_missing")
        return plugins[key].enabled

    async def async_plugin(self, key: str, enabled: bool) -> None:
        """Check installation immediately before mutating a single membership."""
        self._check_ready()
        async with self._lock:
            if key not in self.selected:
                raise _error("plugin_missing")
            if await self._refresh_plugin(key) == enabled:
                return
            # A failed import can disable the plugin again before HTTP 500.
            confirmed = await self._write_once(
                lambda: self.client.set_plugin(key, enabled),
                lambda: self._refresh_plugin(key),
            )
            if confirmed != enabled:
                raise _error("cannot_confirm")

    async def async_restart(self) -> None:
        """Drain pending commands and wait one save interval before a single POST."""
        self._check_ready()
        self.restarting = True
        self.async_update_listeners()
        uncertain = False
        try:
            async with self._lock:
                if (remaining := self._save_until - monotonic()) > 0:
                    await sleep(remaining)
                if self._closing:
                    return
                if not self.last_update_success:
                    raise _error("cannot_connect")
                try:
                    await self.client.restart()
                except DeviceBusy as err:
                    raise _error("busy") from err
                except ArtMatrixError:
                    uncertain = True
                # Stock schedules a reset one second after responding.
                await sleep(2)
            await self.async_refresh()
            if uncertain:
                raise _error("restart_uncertain")
        finally:
            self.restarting = False
            self.async_update_listeners()
