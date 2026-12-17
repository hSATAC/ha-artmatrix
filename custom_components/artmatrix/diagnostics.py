"""Allowlisted diagnostics without addresses, identifiers or raw responses."""

import re
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .coordinator import ArtMatrixEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ArtMatrixEntry
) -> dict[str, Any]:
    """Use cached data only, including during a connection failure."""
    if entry.state is not ConfigEntryState.LOADED:
        return {"available": False, "firmware": None, "error": "not_loaded"}
    coordinator = entry.runtime_data
    firmware = coordinator.data.settings.firmware
    if firmware and not re.fullmatch(
        r"v?[0-9]+[.][0-9]+[.][0-9]+|[0-9]{4}-[0-9]{2}-[0-9]{2}", firmware
    ):
        firmware = None
    return {
        "available": coordinator.last_update_success and not coordinator.restarting,
        "firmware": firmware,
        "error": coordinator.error
        or (
            "inventory_failed"
            if coordinator.selected and coordinator.data.plugins is None
            else None
        ),
    }
