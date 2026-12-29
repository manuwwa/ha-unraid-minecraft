from homeassistant.components.switch import SwitchEntity

from .entity import ManagerEntity


async def async_setup_entry(hass, entry, add):
    add([ServerSwitch(entry.runtime_data, "power")])


class ServerSwitch(ManagerEntity, SwitchEntity):
    _attr_icon = "mdi:power"

    @property
    def is_on(self):
        return self.coordinator.server["state"] == "RUNNING"

    async def async_turn_on(self, **kwargs):
        await self.coordinator.start()

    async def async_turn_off(self, **kwargs):
        await self.coordinator.stop()
