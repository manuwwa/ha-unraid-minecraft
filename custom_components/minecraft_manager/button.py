from homeassistant.components.button import ButtonEntity

from .entity import ManagerEntity


async def async_setup_entry(hass, entry, add):
    add([RefreshServers(entry.runtime_data, "refresh"),
         CheckUpdates(entry.runtime_data, "check")])


class RefreshServers(ManagerEntity, ButtonEntity):
    _attr_icon = "mdi:magnify"

    @property
    def available(self):
        return True

    async def async_press(self):
        await self.coordinator.refresh_servers()


class CheckUpdates(ManagerEntity, ButtonEntity):
    _attr_icon = "mdi:refresh"

    async def async_press(self):
        await self.coordinator.check_updates()
