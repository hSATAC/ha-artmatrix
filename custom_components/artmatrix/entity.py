"""Entity identity shared by the controls on one board."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ArtMatrixCoordinator, ArtMatrixEntry


class ArtMatrixEntity(CoordinatorEntity[ArtMatrixCoordinator]):
    """Group entities by config entry, independent of a change of address."""

    _attr_has_entity_name = True

    def __init__(self, entry: ArtMatrixEntry, key: str) -> None:
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Art Matrix",
            manufacturer="Pimoroni",
            model="Art Matrix",
            sw_version=self.coordinator.data.settings.firmware,
            configuration_url=str(self.coordinator.client.url),
        )

    @property
    def available(self) -> bool:
        return super().available and not self.coordinator.restarting
