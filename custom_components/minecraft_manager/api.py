"""Unraid GraphQL client."""
import json
import logging
import time
from contextlib import asynccontextmanager

from aiohttp import ClientError, ClientTimeout
from homeassistant.exceptions import HomeAssistantError

from .address import stats_url
from .queries import DISCOVER

_LOGGER = logging.getLogger(__name__)


class UnraidClient:
    def __init__(self, session, server, key, *, trust_untrusted=False):
        self.session = session
        self.server = server
        self.key = key
        self.verify_ssl = not (server.scheme == "https" and trust_untrusted)

    async def gql(self, query, variables=None, timeout=30, partial=False):
        url = self.server / "graphql"
        _LOGGER.debug("Request to %s: %s variables=%s", url, query, variables)
        started = time.monotonic()
        try:
            async with self.session.post(
                url, json={"query": query, "variables": variables or {}},
                allow_redirects=False, ssl=self.verify_ssl,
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

    async def containers(self, timeout=60):
        data = await self.gql(DISCOVER, timeout=timeout)
        try:
            containers = data["docker"]["containers"]
        except (KeyError, TypeError) as err:
            raise HomeAssistantError("Missing container list") from err
        if not isinstance(containers, list):
            raise HomeAssistantError("Invalid container list")
        return containers

    @asynccontextmanager
    async def stats_connection(self):
        async with self.session.ws_connect(
            stats_url(self.server), ssl=self.verify_ssl, protocols=("graphql-transport-ws",)
        ) as ws:
            # aiohttp follows WebSocket redirects. Don't send the key after a TLS downgrade.
            if self.server.scheme == "https" and not ws.get_extra_info("ssl_object"):
                raise ClientError("Insecure WebSocket redirect")
            await ws.send_json({"type": "connection_init", "payload": {"x-api-key": self.key}})
            yield ws
