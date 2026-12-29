from homeassistant.components.button import ButtonEntity

from .entity import ManagerEntity


async def async_setup_entry(hass, entry, add):
    add([CheckUpdates(entry.runtime_data, "check")])


class CheckUpdates(ManagerEntity, ButtonEntity):
    _attr_icon = "mdi:refresh"

    async def async_press(self):
        await self.coordinator.gql("mutation { refreshDockerDigests }", timeout=180)
        await self.coordinator.async_refresh()
