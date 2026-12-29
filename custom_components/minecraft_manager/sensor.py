from homeassistant.components.sensor import SensorEntity

from .coordinator import to_gib
from .entity import ManagerEntity

STATS_KEYS = {"cpu", "ram", "ram_pct", "net", "disk"}

# key, unit, icon, value(server, stats)
SENSORS = [
    ("state", None, "mdi:server", lambda s, t: s["state"].lower()),
    ("uptime", None, "mdi:timer-outline", lambda s, t: s.get("status")),
    ("cpu", "%", "mdi:cpu-64-bit",
     lambda s, t: round(t["cpuPercent"], 1) if t else None),
    ("ram", "GiB", "mdi:memory", lambda s, t: to_gib(t.get("memUsage"))),
    ("ram_pct", "%", "mdi:memory",
     lambda s, t: round(t["memPercent"], 1) if t else None),
    ("net", None, "mdi:lan", lambda s, t: t.get("netIO")),
    ("disk", None, "mdi:harddisk", lambda s, t: t.get("blockIO")),
    ("image", None, "mdi:docker", lambda s, t: s.get("image")),
]


async def async_setup_entry(hass, entry, add):
    add([ServerSensor(entry.runtime_data, *row) for row in SENSORS])


class ServerSensor(ManagerEntity, SensorEntity):
    def __init__(self, manager, key, unit, icon, value):
        super().__init__(manager, key)
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        self._value = value
        self._uses_stats = key in STATS_KEYS
        self._attr_entity_registry_enabled_default = not self._uses_stats

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if self._uses_stats:
            self.coordinator.stats_users += 1

    async def async_will_remove_from_hass(self):
        if self._uses_stats:
            self.coordinator.stats_users -= 1

    @property
    def native_value(self):
        return self._value(self.coordinator.server, self.coordinator.stats)
