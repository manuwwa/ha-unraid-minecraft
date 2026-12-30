from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .entity import ManagerEntity


async def async_setup_entry(hass, entry, add):
    add([UpdateAvailable(entry.runtime_data, "update_available")])


class UpdateAvailable(ManagerEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.UPDATE

    @property
    def is_on(self):
        return self.coordinator.update_available
