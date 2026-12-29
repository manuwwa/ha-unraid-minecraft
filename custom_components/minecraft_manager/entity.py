from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class ManagerEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, manager, key):
        super().__init__(manager)
        entry_id = manager.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)}, name="Minecraft Server Manager",
            manufacturer="Unraid")

    @property
    def available(self):
        return super().available and self.coordinator.server is not None
