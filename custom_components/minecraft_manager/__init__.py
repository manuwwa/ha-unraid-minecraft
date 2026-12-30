from datetime import timedelta

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .const import PLATFORMS
from .coordinator import Manager

FIRST_CHECK_DELAY = 60  # seconds
CHECK_INTERVAL = timedelta(hours=12)


async def async_setup_entry(hass, entry):
    manager = Manager(hass, entry)
    await manager.load()
    await manager.async_config_entry_first_refresh()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    @callback
    def check_updates(_now):
        entry.async_create_background_task(hass, manager.check_updates(), "update_check")

    entry.async_on_unload(async_call_later(hass, FIRST_CHECK_DELAY, check_updates))
    entry.async_on_unload(async_track_time_interval(hass, check_updates, CHECK_INTERVAL))
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
