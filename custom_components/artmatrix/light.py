"""Panel brightness. Zero darkens the display while the board stays active."""

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity

from .coordinator import ArtMatrixEntry
from .entity import ArtMatrixEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArtMatrixEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([Display(entry)])


class Display(ArtMatrixEntity, LightEntity, RestoreEntity):
    """Restore the last confirmed nonzero percentage on a plain turn-on."""

    _attr_translation_key = "display"
    _attr_color_mode = ColorMode.BRIGHTNESS

    def __init__(self, entry: ArtMatrixEntry) -> None:
        super().__init__(entry, "display")
        self._attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if not self.is_on and (stored := await self.async_get_last_extra_data()):
            level = stored.as_dict().get("last_level")
            if type(level) is int and 1 <= level <= 100:
                self.coordinator.last_level = level

    @property
    def extra_restore_state_data(self) -> RestoredExtraData:
        return RestoredExtraData({"last_level": self.coordinator.last_level})

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.settings.brightness > 0

    @property
    def brightness(self) -> int:
        return round(self.coordinator.data.settings.brightness * 255 / 100)

    async def async_turn_on(self, **kwargs: Any) -> None:
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        if brightness:
            brightness = max(1, round(brightness * 100 / 255))
        await self.coordinator.async_brightness(brightness)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_brightness(0)
