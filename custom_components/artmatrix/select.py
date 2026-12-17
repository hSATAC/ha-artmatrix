"""Stock brightness shortcuts for the display light."""

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ArtMatrixEntry
from .entity import ArtMatrixEntity

PARALLEL_UPDATES = 0

_PRESETS = {0: "off", 30: "low", 60: "medium", 100: "full"}
_LEVELS = {name: level for level, name in _PRESETS.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArtMatrixEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([BrightnessPreset(entry, "brightness_preset")])


class BrightnessPreset(ArtMatrixEntity, SelectEntity):
    """Show the exact preset or Custom for a non-preset display level."""

    _attr_translation_key = "brightness_preset"

    @property
    def current_option(self) -> str:
        return _PRESETS.get(self.coordinator.data.settings.brightness, "custom")

    @property
    def options(self) -> list[str]:
        """Keep next and previous ordered by brightness even on a custom level."""
        choices = _PRESETS.copy()
        choices.setdefault(self.coordinator.data.settings.brightness, "custom")
        return [choices[level] for level in sorted(choices)]

    async def async_select_option(self, option: str) -> None:
        """Custom only describes the active slider value."""
        if option != "custom":
            await self.coordinator.async_brightness(_LEVELS[option])
