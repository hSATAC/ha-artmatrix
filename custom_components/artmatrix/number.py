"""Global rotation interval exposed in exact seconds."""

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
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
    async_add_entities([RotationInterval(entry, "rotation_interval")])


class RotationInterval(ArtMatrixEntity, NumberEntity):
    """Set dwell time without changing plugin order."""

    _attr_translation_key = "rotation_interval"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_native_min_value = 1
    _attr_native_max_value = 86400
    _attr_native_step = 1

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.settings.interval

    async def async_set_native_value(self, value: float) -> None:
        if not value.is_integer():
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="whole_seconds"
            )
        await self.coordinator.async_interval(int(value))
