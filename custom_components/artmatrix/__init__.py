"""Pimoroni Art Matrix integration."""

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ArtMatrixClient
from .coordinator import ArtMatrixCoordinator, ArtMatrixEntry

PLATFORMS = (
    Platform.LIGHT,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.BUTTON,
)


async def async_setup_entry(hass: HomeAssistant, entry: ArtMatrixEntry) -> bool:
    """Probe the board and share one coordinator across all platforms."""
    client = ArtMatrixClient(async_get_clientsession(hass), entry.data[CONF_HOST])
    coordinator = ArtMatrixCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ArtMatrixEntry) -> bool:
    """Remove all entities before Home Assistant shuts down the coordinator."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
