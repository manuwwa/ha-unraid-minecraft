from homeassistant.helpers.storage import Store

from .const import DOMAIN, PLATFORMS
from .coordinator import Manager


async def async_setup_entry(hass, entry):
    manager = Manager(hass, entry)
    saved = await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_load()
    manager.selected = (saved or {}).get("selected")
    await manager.async_config_entry_first_refresh()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
