"""Set-up: the address is enough; everything else is detected."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from aiofenecon import (
    FeneconAuthError,
    FeneconConnectionError,
    FeneconError,
    RestClient,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_DIAGNOSTICS,
    CONF_MODBUS_PORT,
    CONF_SCAN_FAST,
    CONF_SCAN_SLOW,
    CONF_SETPOINT_TIMEOUT,
    DEFAULT_MODBUS_PORT,
    DEFAULT_PORT,
    DEFAULT_SCAN_FAST,
    DEFAULT_SCAN_SLOW,
    DEFAULT_SETPOINT_TIMEOUT,
    DOMAIN,
)

_PORT = vol.All(vol.Coerce(int), vol.Range(min=1, max=65535))


class FeneconConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            rest = RestClient(
                host, port=user_input[CONF_PORT], session=async_get_clientsession(self.hass)
            )
            try:
                await rest.read_value("_sum", "State")
                found = await rest.read_many(["_host/Hostname"])
            except FeneconConnectionError:
                errors["base"] = "cannot_connect"
            except FeneconAuthError:
                errors["base"] = "invalid_auth"
            except FeneconError:
                errors["base"] = "not_fems"
            else:
                hostname = found["_host/Hostname"].value if found else None
                await self.async_set_unique_id(str(hostname or host).lower())
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(
                    title=str(hostname or f"FEMS {host}"),
                    data={**user_input, CONF_HOST: host},
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): _PORT,
                # 0 switches Modbus/TCP off.
                vol.Required(CONF_MODBUS_PORT, default=DEFAULT_MODBUS_PORT): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=65535)
                ),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return FeneconOptionsFlow()


class FeneconOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_FAST, default=options.get(CONF_SCAN_FAST, DEFAULT_SCAN_FAST)
                ): vol.All(vol.Coerce(int), vol.Range(min=2, max=60)),
                vol.Required(
                    CONF_SCAN_SLOW, default=options.get(CONF_SCAN_SLOW, DEFAULT_SCAN_SLOW)
                ): vol.All(vol.Coerce(int), vol.Range(min=10, max=600)),
                vol.Required(
                    CONF_SETPOINT_TIMEOUT,
                    default=options.get(CONF_SETPOINT_TIMEOUT, DEFAULT_SETPOINT_TIMEOUT),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=240)),
                vol.Required(CONF_DIAGNOSTICS, default=options.get(CONF_DIAGNOSTICS, False)): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
