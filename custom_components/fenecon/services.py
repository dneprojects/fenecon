"""Services: hold a storage set-point, release it."""

from __future__ import annotations

from typing import TYPE_CHECKING

import voluptuous as vol
from aiofenecon import EssMode
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN

if TYPE_CHECKING:
    from .control import Control

SERVICE_SET_ESS_POWER = "set_ess_power"
SERVICE_RELEASE = "release"

MODES = {
    "equals": EssMode.EQUALS,
    "at_most": EssMode.AT_MOST,
    "at_least": EssMode.AT_LEAST,
}

_TARGET = {vol.Optional("device_id"): cv.string}
_SET_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Optional("mode", default="equals"): vol.In(MODES),
        vol.Required("power"): vol.All(vol.Coerce(int), vol.Range(min=-1_000_000, max=1_000_000)),
        vol.Optional("duration"): cv.positive_time_period,
    }
)
_RELEASE_SCHEMA = vol.Schema(_TARGET)


def _fail(key: str) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=key)


def _resolve(hass: HomeAssistant, call: ServiceCall) -> tuple[Control, str]:
    """Find the storage system a call means: its device, the hub, or the only one."""
    entries = {e.entry_id: e for e in hass.config_entries.async_loaded_entries(DOMAIN)}
    device_id = call.data.get("device_id")
    if device_id is None:
        if len(entries) != 1:
            raise _fail("device_required")
        entry_id, component = next(iter(entries)), None
    else:
        device = dr.async_get(hass).async_get(device_id)
        ident = next((i[1] for i in device.identifiers if i[0] == DOMAIN), None) if device else None
        entry_id = next((e for e in entries if ident and ident.startswith(e)), "")
        if not entry_id or ident is None:
            raise _fail("unknown_device")
        component = ident[len(entry_id) + 1 :] or None
    control: Control = entries[entry_id].runtime_data.control
    if not control.available:
        raise _fail("no_write_access")
    if component is None:
        if len(control.ess) != 1:
            raise _fail("device_required")
        component = control.ess[0]
    elif component not in control.ess:
        raise _fail("unknown_device")
    return control, component


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    async def set_ess_power(call: ServiceCall) -> None:
        control, component = _resolve(hass, call)
        duration = call.data.get("duration")
        await control.set_power(
            component,
            MODES[call.data["mode"]],
            call.data["power"],
            duration.total_seconds() if duration else None,
        )

    async def release(call: ServiceCall) -> None:
        control, component = _resolve(hass, call)
        await control.release(component)

    hass.services.async_register(DOMAIN, SERVICE_SET_ESS_POWER, set_ess_power, _SET_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_RELEASE, release, _RELEASE_SCHEMA)
