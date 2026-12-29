from homeassistant.components.update import UpdateEntity, UpdateEntityFeature

from .entity import ManagerEntity


async def async_setup_entry(hass, entry, add):
    add([ServerUpdate(entry.runtime_data, "update")])


class ServerUpdate(ManagerEntity, UpdateEntity):
    _attr_supported_features = UpdateEntityFeature.INSTALL

    @property
    def title(self):
        return self.coordinator.selected

    @property
    def installed_version(self):
        return self.coordinator.server["imageId"].split(":")[-1][:12]

    @property
    def latest_version(self):
        available = self.coordinator.server.get("isUpdateAvailable")
        if available is None:
            return None
        return "new image" if available else self.installed_version

    async def async_install(self, version, backup, **kwargs):
        async with self.coordinator.lock:
            await self.coordinator.action(
                "updateContainer", self.coordinator.server["id"], timeout=900)
            await self.coordinator.async_refresh()
