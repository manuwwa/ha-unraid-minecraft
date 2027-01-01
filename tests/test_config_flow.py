"""Offline flow tests with Home Assistant and a simulated Unraid API."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

pytest.importorskip("homeassistant")
from custom_components.minecraft_manager import config_flow
from custom_components.minecraft_manager.const import CONF_TRUST_UNTRUSTED


@pytest.fixture
def flow(monkeypatch):
    flow = config_flow.Flow()
    flow.hass = MagicMock()
    flow.context = {"source": "user"}
    flow.handler = "minecraft_manager"
    flow.flow_id = "test"
    entries = flow.hass.config_entries
    entries.async_entries.return_value = []
    entries.async_entry_for_domain_unique_id.return_value = None
    entries.flow.async_progress_by_handler.return_value = []
    session = MagicMock()
    response = session.post.return_value.__aenter__.return_value
    response.status = 200
    response.text = AsyncMock(return_value='{"data":{"docker":{"containers":[]}}}')
    monkeypatch.setattr(config_flow, "async_get_clientsession", lambda hass: session)
    return flow


@pytest.fixture
def legacy(flow):
    entry = SimpleNamespace(entry_id="old", data={"host": "tower", "api_key": "saved"},
                            unique_id="tower", update_listeners=[])
    entries = flow.hass.config_entries
    entries.async_entries.return_value = [entry]
    entries.async_get_known_entry.return_value = entry
    return entry


def test_setup(flow):
    result = asyncio.run(flow.async_step_user({"host": "tower", "api_key": "key"}))
    assert result["errors"] == {"host": "invalid_url"}
    result = asyncio.run(flow.async_step_user({"host": "https://tower/", "api_key": "key"}))
    assert result["data"] == {
        "host": "https://tower", "api_key": "key", CONF_TRUST_UNTRUSTED: False
    }
    request = config_flow.async_get_clientsession(flow.hass).post.call_args
    assert str(request.args[0]) == "https://tower/graphql"
    assert request.kwargs["allow_redirects"] is False
    assert request.kwargs["ssl"] is True


def test_duplicate_legacy(flow, legacy):
    result = asyncio.run(flow.async_step_user({"host": "https://Tower", "api_key": "key"}))
    assert result["reason"] == "already_configured"
    config_flow.async_get_clientsession(flow.hass).post.assert_not_called()


def test_reconfigure(flow, legacy):
    flow.context = {"source": "reconfigure", "entry_id": legacy.entry_id}
    form = asyncio.run(flow.async_step_reconfigure())
    assert form["data_schema"]({}) == {"host": "http://tower", CONF_TRUST_UNTRUSTED: False}
    result = asyncio.run(flow.async_step_reconfigure({"host": "https://tower.local:8443"}))
    assert result["reason"] == "reconfigure_successful"
    entries = flow.hass.config_entries
    updates = entries.async_update_entry.call_args.kwargs
    assert updates["entry"] is legacy
    assert updates["data"] == {
        "host": "https://tower.local:8443", "api_key": "saved", CONF_TRUST_UNTRUSTED: False
    }
    assert updates["unique_id"] == "tower.local:8443"
    entries.async_schedule_reload.assert_called_once_with(legacy.entry_id)


def test_failed_reconfigure(flow, legacy):
    flow.context = {"source": "reconfigure", "entry_id": legacy.entry_id}
    session = config_flow.async_get_clientsession(flow.hass)
    session.post.side_effect = aiohttp.ClientConnectorCertificateError(MagicMock(), ValueError())
    result = asyncio.run(flow.async_step_reconfigure({"host": "https://tower"}))
    assert result["errors"] == {"base": "invalid_certificate"}
    flow.hass.config_entries.async_update_entry.assert_not_called()
    session.post.assert_called_once()


def test_reconfigure_invalid_response(flow, legacy):
    flow.context = {"source": "reconfigure", "entry_id": legacy.entry_id}
    session = config_flow.async_get_clientsession(flow.hass)
    session.post.return_value.__aenter__.return_value.text.return_value = '{"data":{}}'
    result = asyncio.run(flow.async_step_reconfigure({"host": "https://tower"}))
    assert result["errors"] == {"base": "cannot_connect"}
    flow.hass.config_entries.async_update_entry.assert_not_called()


def test_websocket_downgrade(flow):
    session = config_flow.async_get_clientsession(flow.hass)
    ws = session.ws_connect.return_value.__aenter__.return_value
    ws.get_extra_info = MagicMock(return_value=None)
    api = config_flow.UnraidClient(session, config_flow.server_url("https://tower"), "saved")

    async def connect():
        async with api.stats_connection():
            pytest.fail("Unexpected insecure connection")

    with pytest.raises(aiohttp.ClientError):
        asyncio.run(connect())
    ws.send_json.assert_not_called()


@pytest.mark.parametrize(("scheme", "enabled"), [("https", True), ("http", False)])
def test_trust_option(flow, scheme, enabled):
    form = asyncio.run(flow.async_step_user())
    assert form["data_schema"]({"api_key": "key"})[CONF_TRUST_UNTRUSTED] is False
    result = asyncio.run(flow.async_step_user({
        "host": f"{scheme}://tower", "api_key": "key", CONF_TRUST_UNTRUSTED: True
    }))
    assert result["data"][CONF_TRUST_UNTRUSTED] is enabled
    session = config_flow.async_get_clientsession(flow.hass)
    assert session.post.call_args.kwargs["ssl"] is not enabled


def test_restore_certificate_checks(flow, legacy):
    legacy.data.update({"host": "https://tower", CONF_TRUST_UNTRUSTED: True})
    flow.context = {"source": "reconfigure", "entry_id": legacy.entry_id}
    form = asyncio.run(flow.async_step_reconfigure())
    assert form["data_schema"]({})[CONF_TRUST_UNTRUSTED] is True
    asyncio.run(flow.async_step_reconfigure({"host": "https://tower", CONF_TRUST_UNTRUSTED: False}))
    session = config_flow.async_get_clientsession(flow.hass)
    assert session.post.call_args.kwargs["ssl"] is True
    updates = flow.hass.config_entries.async_update_entry.call_args.kwargs
    assert updates["data"][CONF_TRUST_UNTRUSTED] is False


@pytest.mark.parametrize("trust", [False, True])
def test_stats_certificate_checks(flow, trust):
    session = config_flow.async_get_clientsession(flow.hass)
    ws = session.ws_connect.return_value.__aenter__.return_value
    ws.get_extra_info = MagicMock(return_value=object())
    api = config_flow.UnraidClient(
        session, config_flow.server_url("https://tower"), "saved", trust_untrusted=trust
    )

    async def connect():
        async with api.stats_connection():
            assert session.ws_connect.call_args.kwargs["ssl"] is not trust

    asyncio.run(connect())
