import asyncio
import logging
import re
from datetime import timedelta

from aiohttp import ClientError, ClientTimeout
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, LABEL

_LOGGER = logging.getLogger(__name__)
QUERY = "{ docker { containers { id names image imageId state status labels isUpdateAvailable } } }"
STATS = "subscription { dockerContainerStats { id cpuPercent memUsage memPercent netIO blockIO } }"
UNITS = {"B": 1, "kB": 1e3, "KB": 1e3, "MB": 1e6, "GB": 1e9,
         "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3, "TiB": 1024**4}


def to_gib(text):
    """'1.5GiB / 31GiB' -> 1.5"""
    match = re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", text or "")
    if not match or match[2] not in UNITS:
        return None
    return round(float(match[1]) * UNITS[match[2]] / 1024**3, 2)


class Manager(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN,
                         update_interval=timedelta(seconds=15))
        host = entry.data["host"].strip().split("://")[-1].split("/")[0]
        self.url = f"http://{host}/graphql"
        self.key = entry.data["api_key"]
        self.session = async_get_clientsession(hass)
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.selected = None
        self.stats = {}
        self.lock = asyncio.Lock()

    async def gql(self, query, variables=None, timeout=30):
        async with self.session.post(
            self.url, json={"query": query, "variables": variables or {}},
            headers={"x-api-key": self.key}, timeout=ClientTimeout(total=timeout),
        ) as response:
            body = await response.json(content_type=None)
        if body.get("errors"):
            raise HomeAssistantError(body["errors"][0]["message"])
        return body["data"]

    async def _async_update_data(self):
        try:
            data = await self.gql(QUERY)
        except (ClientError, TimeoutError, ValueError, HomeAssistantError) as err:
            raise UpdateFailed(str(err)) from err
        servers = {c["labels"][LABEL]: c for c in data["docker"]["containers"]
                   if (c.get("labels") or {}).get(LABEL)}
        if self.selected not in servers:
            running = [n for n, c in servers.items() if c["state"] == "RUNNING"]
            self.selected = (running or sorted(servers) or [None])[0]
        await self._read_stats(servers.get(self.selected))
        return servers

    async def _read_stats(self, server):
        self.stats = {}
        if not server or server["state"] != "RUNNING":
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

    async def select(self, name):
        self.selected = name
        await self.store.async_save({"selected": name})
        await self.async_refresh()

    async def action(self, action, container_id, timeout=90):
        await self.gql(
            f"mutation ($id: PrefixedID!) {{ docker {{ {action}(id: $id) {{ id }} }} }}",
            {"id": container_id}, timeout)

    async def start(self):
        async with self.lock:
            name = self.selected
            await self.async_refresh()
            target = self.data[name]
            for other in self.data.values():
                if other["state"] == "RUNNING" and other["id"] != target["id"]:
                    await self.action("stop", other["id"])
            if target["state"] != "RUNNING":
                await self.action("start", target["id"])
            await self.async_refresh()

    async def stop(self):
        async with self.lock:
            await self.action("stop", self.server["id"])
            await self.async_refresh()
