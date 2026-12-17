"""Ambient lighting and individually selected plugin rotation controls."""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import ArtMatrixEntry
from .entity import ArtMatrixEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArtMatrixEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    selected = entry.runtime_data.selected
    prefix = f"{entry.entry_id}_plugin_"
    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            item.domain == "switch"
            and item.platform == DOMAIN
            and item.unique_id.startswith(prefix)
            and item.unique_id.removeprefix(prefix) not in selected
        ):
            registry.async_remove(item.entity_id)
    async_add_entities(
        [
            AmbientLEDs(entry, "ambient_leds"),
            *(PluginSwitch(entry, key) for key in selected),
        ]
    )


class AmbientLEDs(ArtMatrixEntity, SwitchEntity):
    """Report the enabled flag even when the display is dark."""

    _attr_translation_key = "ambient_leds"

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.settings.ambient

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_ambient(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_ambient(False)


class PluginSwitch(ArtMatrixEntity, SwitchEntity):
    """Report rotation membership, independent of the currently displayed frame."""

    _attr_translation_key = "plugin"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: ArtMatrixEntry, key: str) -> None:
        super().__init__(entry, f"plugin_{key}")
        self._key = key
        plugins = self.coordinator.data.plugins or {}
        self._attr_translation_placeholders = {
            "plugin": plugins[key].name if key in plugins else key
        }

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None

    @property
    def is_on(self) -> bool | None:
        plugins = self.coordinator.data.plugins
        if plugins is None or self._key not in plugins:
            return None
        return plugins[self._key].enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_plugin(self._key, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_plugin(self._key, False)
