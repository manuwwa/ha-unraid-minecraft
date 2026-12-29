from homeassistant.components.select import SelectEntity

from .entity import ManagerEntity


async def async_setup_entry(hass, entry, add):
    add([ServerSelect(entry.runtime_data, "server")])


class ServerSelect(ManagerEntity, SelectEntity):
    _attr_icon = "mdi:minecraft"

    @property
    def available(self):
        return bool(self.coordinator.servers)

    @property
    def options(self):
        return sorted(self.coordinator.servers)

    @property
    def current_option(self):
        return self.coordinator.selected

    async def async_select_option(self, option):
        await self.coordinator.select(option)
