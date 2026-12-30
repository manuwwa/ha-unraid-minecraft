import asyncio
import json
import logging
import re
import time
from datetime import timedelta

from aiohttp import ClientError, ClientTimeout
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, LABEL
from .queries import DISCOVER, STATS, STATUS_FIELDS

_LOGGER = logging.getLogger(__name__)
INTERVAL = timedelta(seconds=60)
UNITS = {"B": 1, "kB": 1e3, "KB": 1e3, "MB": 1e6, "GB": 1e9,
         "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3, "TiB": 1024**4}
ERRORS = (ClientError, TimeoutError, ValueError, HomeAssistantError)


def to_gib(text):
    """'1.5GiB / 31GiB' -> 1.5"""
    match = re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", text or "")
    if not match or match[2] not in UNITS:
        return None
    return round(float(match[1]) * UNITS[match[2]] / 1024**3, 2)


class Manager(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN,
                         update_interval=INTERVAL)
        host = entry.data["host"].strip().split("://")[-1].split("/")[0]
        self.url = f"http://{host}/graphql"
        self.key = entry.data["api_key"]
        self.session = async_get_clientsession(hass)
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.servers = {}  # name -> container id, filled by discover()
        self.selected = None
        self.updates = {}  # container id -> bool, filled by check_updates()
        self.stats = {}
        self.stats_users = 0  # enabled stats entities
        self.lock = asyncio.Lock()

    async def load(self):
        saved = await self.store.async_load() or {}
        self.servers = saved.get("servers", {})
        self.selected = saved.get("selected")
        if not self.servers:
            try:
                await self.discover()
            except ERRORS as err:
                _LOGGER.warning("Discovery failed: %s %s", type(err).__name__, err)

    async def save(self):
        await self.store.async_save({"servers": self.servers, "selected": self.selected})

    async def gql(self, query, variables=None, timeout=30, partial=False):
        _LOGGER.debug("Request to %s: %s variables=%s", self.url, query, variables)
        started = time.monotonic()
        try:
            async with self.session.post(
                self.url, json={"query": query, "variables": variables or {}},
                headers={"x-api-key": self.key}, timeout=ClientTimeout(total=timeout),
            ) as response:
                status, text = response.status, await response.text()
        except (ClientError, TimeoutError) as err:
            _LOGGER.warning("Request failed after %.1f s: %s %s, query: %s",
                            time.monotonic() - started, type(err).__name__, err, query)
            raise
        _LOGGER.debug("Response %s in %.1f s: %s",
                      status, time.monotonic() - started, text[:2000])
        try:
            body = json.loads(text)
            data, errors = body.get("data"), body.get("errors")
        except (ValueError, AttributeError) as err:
            raise HomeAssistantError(f"HTTP {status}, not a GraphQL response: {text[:200]}") from err
        if errors:
            messages = "; ".join(str(e.get("message")) for e in errors)
            _LOGGER.warning("API errors (HTTP %s): %s, query: %s", status, messages, query)
            if not (partial and data):
                raise HomeAssistantError(messages)
        elif status >= 400 or data is None:
            raise HomeAssistantError(f"HTTP {status}: {text[:200]}")
        return data

    async def discover(self):
        """List all containers once and remember the labelled ones."""
        data = await self.gql(DISCOVER, timeout=60)
        self.servers = {c["labels"][LABEL]: c["id"] for c in data["docker"]["containers"]
                        if (c.get("labels") or {}).get(LABEL)}
        _LOGGER.info("Discovery: %d containers, labelled: %s",
                     len(data["docker"]["containers"]), list(self.servers) or "none")
        if not self.servers:
            _LOGGER.warning("No container has the '%s' label", LABEL)
        if self.selected not in self.servers:
            self.selected = min(self.servers, default=None)
        await self.save()

    async def _async_update_data(self):
        """Ask only for the status of the remembered containers."""
        if not self.servers:
            return {}
        names = list(self.servers)
        args = ", ".join(f"$id{i}: PrefixedID!" for i in range(len(names)))
        fields = " ".join(f"s{i}: container(id: $id{i}) {{ {STATUS_FIELDS} }}"
                          for i in range(len(names)))
        try:
            data = await self.gql(
                f"query ({args}) {{ docker {{ {fields} }} }}",
                {f"id{i}": self.servers[n] for i, n in enumerate(names)}, partial=True)
            result = {n: data["docker"][f"s{i}"] for i, n in enumerate(names)}
        except (*ERRORS, KeyError, TypeError) as err:
            raise UpdateFailed(f"{type(err).__name__}: {err}") from err
        missing = [n for n, c in result.items() if not c]
        if missing:
            _LOGGER.warning("Containers not found: %s. Refresh the server list", missing)
        running = self.running(result)
        if running and self.selected not in running:
            self.selected = running[0]
            await self.save()
        await self._read_stats(result.get(self.selected))
        return result

    async def _read_stats(self, server):
        self.stats = {}
        if not self.stats_users or not server or server["state"] != "RUNNING":
            return
        wanted = server["id"].split(":")[-1]
        try:
            async with asyncio.timeout(8):
                async with self.session.ws_connect(
                    self.url.replace("http", "ws", 1),
                    protocols=("graphql-transport-ws",),
                ) as ws:
                    await ws.send_json({"type": "connection_init",
                                        "payload": {"x-api-key": self.key}})
                    async for msg in ws:
                        message = msg.json()
                        if message["type"] == "connection_ack":
                            await ws.send_json({"id": "1", "type": "subscribe",
                                                "payload": {"query": STATS}})
                        elif message["type"] == "next":
                            stats = message["payload"]["data"]["dockerContainerStats"]
                            if stats["id"].split(":")[-1] == wanted:
                                self.stats = stats
                                return
                        elif message["type"] == "error":
                            _LOGGER.warning("Stats error: %s", message["payload"])
                            return
        except (ClientError, TimeoutError, ValueError, TypeError, KeyError) as err:
            _LOGGER.debug("No stats: %r", err)

    @property
    def server(self):
        return (self.data or {}).get(self.selected)

    @staticmethod
    def running(servers):
        return [n for n, c in (servers or {}).items() if c and c["state"] == "RUNNING"]

    async def select(self, name):
        await self.async_refresh()
        running = self.running(self.data)
        if running and name not in running:
            raise HomeAssistantError(f"Stop {running[0]} before choosing another server")
        self.selected = name
        await self.save()
        await self.async_refresh()

    async def refresh_servers(self):
        async with self.lock:
            await self.discover()
            await self.async_refresh()

    async def check_updates(self):
        """Lazy background check, it must never disturb status polling."""
        if not self.servers:
            return
        ids = list(self.servers.values())
        try:
            await self.gql("mutation { refreshDockerDigests }", timeout=180)
        except ERRORS as err:
            _LOGGER.warning("Could not refresh image digests: %s %s", type(err).__name__, err)
        args = ", ".join(f"$id{i}: PrefixedID!" for i in range(len(ids)))
        fields = " ".join(f"s{i}: container(id: $id{i}) {{ isUpdateAvailable }}"
                          for i in range(len(ids)))
        try:
            data = await self.gql(f"query ({args}) {{ docker {{ {fields} }} }}",
                                  {f"id{i}": x for i, x in enumerate(ids)},
                                  timeout=120, partial=True)
            for i, container_id in enumerate(ids):
                found = data["docker"][f"s{i}"]
                if found:
                    self.updates[container_id] = found["isUpdateAvailable"]
        except (*ERRORS, KeyError, TypeError) as err:
            _LOGGER.warning("Update check failed: %s %s", type(err).__name__, err)
            return
        self.async_update_listeners()

    @property
    def update_available(self):
        return self.updates.get(self.server["id"]) if self.server else None

    async def action(self, action, container_id, timeout=90):
        await self.gql(
            f"mutation ($id: PrefixedID!) {{ docker {{ {action}(id: $id) {{ id }} }} }}",
            {"id": container_id}, timeout)

    async def start(self):
        async with self.lock:
            name = self.selected
            await self.async_refresh()
            if not self.last_update_success or not self.data.get(name):
                raise HomeAssistantError("Server not found, refresh the server list")
            target = self.data[name]
            for other in self.data.values():
                if other and other["state"] == "RUNNING" and other["id"] != target["id"]:
                    await self.action("stop", other["id"])
            if target["state"] != "RUNNING":
                await self.action("start", target["id"])
            await self.async_refresh()

    async def stop(self):
        async with self.lock:
            await self.action("stop", self.server["id"])
            await self.async_refresh()

    async def update_server(self):
        async with self.lock:
            name = self.selected
            old_id = self.server["id"]
            await self.action("updateContainer", old_id, timeout=900)
            self.updates.pop(old_id, None)
            await self.discover()  # the container gets a new id
            if name in self.servers:
                self.updates[self.servers[name]] = False
            await self.async_refresh()
