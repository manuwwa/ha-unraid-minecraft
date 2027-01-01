import voluptuous as vol
from aiohttp import ClientConnectorCertificateError, ClientError
from homeassistant import config_entries
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .address import server_url
from .api import UnraidClient
from .const import CONF_TRUST_UNTRUSTED, DOMAIN

PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._configure(user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._configure(user_input, self._get_reconfigure_entry())

    def _form(self, entry, host, trust_untrusted, errors=None):
        key_field = vol.Optional if entry else vol.Required
        return self.async_show_form(
            step_id="reconfigure" if entry else "user",
            data_schema=vol.Schema({
                vol.Required("host", default=host): str,
                key_field("api_key"): PASSWORD,
                vol.Required(CONF_TRUST_UNTRUSTED, default=trust_untrusted): bool,
            }),
            errors=errors or {},
        )

    def _already_configured(self, server, entry):
        # Older unique IDs included the unmodified input, sometimes even a path.
        for other in self._async_current_entries():
            if other is entry:
                continue
            try:
                existing = server_url(other.data["host"], legacy=True)
            except ValueError:
                continue
            if existing.host_port_subcomponent == server.host_port_subcomponent:
                return True
        return False

    async def _configure(self, user_input, entry=None):
        if user_input is None:
            host = "https://"
            if entry:
                host = entry.data["host"]
                try:
                    host = str(server_url(host, legacy=True))
                except ValueError:
                    pass  # Allow correction of invalid legacy addresses.
            trust_untrusted = entry.data.get(CONF_TRUST_UNTRUSTED, False) if entry else False
            return self._form(entry, host, trust_untrusted)

        host = user_input["host"]
        trust_untrusted = user_input.get(CONF_TRUST_UNTRUSTED, False)
        try:
            server = server_url(host)
        except ValueError:
            return self._form(entry, host, trust_untrusted, {"host": "invalid_url"})

        if self._already_configured(server, entry):
            return self.async_abort(reason="already_configured")

        key = user_input.get("api_key") or (entry.data["api_key"] if entry else "")
        trust_untrusted = server.scheme == "https" and trust_untrusted
        api = UnraidClient(
            async_get_clientsession(self.hass), server, key, trust_untrusted=trust_untrusted
        )
        try:
            await api.containers(timeout=15)
        except ClientConnectorCertificateError:
            return self._form(entry, host, trust_untrusted, {"base": "invalid_certificate"})
        except (ClientError, TimeoutError, HomeAssistantError, ValueError):
            return self._form(entry, host, trust_untrusted, {"base": "cannot_connect"})

        data = {"host": str(server), "api_key": key, CONF_TRUST_UNTRUSTED: trust_untrusted}
        await self.async_set_unique_id(server.host_port_subcomponent)
        if entry:
            return self.async_update_reload_and_abort(
                entry, unique_id=self.unique_id, data_updates=data
            )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="Minecraft Server Manager", data=data)
