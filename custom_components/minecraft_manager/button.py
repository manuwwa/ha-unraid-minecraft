from homeassistant.components.button import ButtonEntity

from .entity import ManagerEntity


async def async_setup_entry(hass, entry, add):
    add([RefreshServers(entry.runtime_data, "refresh"),
         UpdateServer(entry.runtime_data, "install")])


class RefreshServers(ManagerEntity, ButtonEntity):
    _attr_icon = "mdi:magnify"

    @property
    def available(self):
        return True

    async def async_press(self):
        await self.coordinator.refresh_servers()


class UpdateServer(ManagerEntity, ButtonEntity):
    _attr_icon = "mdi:update"

    @property
    def available(self):
        return super().available and self.coordinator.update_available is True

    async def async_press(self):
        await self.coordinator.update_server()
