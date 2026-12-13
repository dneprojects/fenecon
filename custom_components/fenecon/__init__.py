"""FENECON FEMS: local REST/JSON and Modbus/TCP."""

from __future__ import annotations

from dataclasses import dataclass

from aiofenecon import Fenecon, FeneconAuthError, FeneconError, System
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_MODBUS_PORT,
    CONF_SCAN_FAST,
    CONF_SCAN_SLOW,
    DEFAULT_MODBUS_PORT,
    DEFAULT_PORT,
    DEFAULT_SCAN_FAST,
    DEFAULT_SCAN_SLOW,
    DOMAIN,
    MANUFACTURER,
)
from .control import Control
from .coordinator import ModbusCoordinator, RestCoordinator
from .services import async_setup_services
from .settings import Setting, plan_settings

PLATFORMS = [
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass(slots=True)
class FeneconData:
    client: Fenecon
    system: System
    rest: RestCoordinator
    modbus: ModbusCoordinator | None
    control: Control
    settings: list[Setting]


type FeneconConfigEntry = ConfigEntry[FeneconData]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: FeneconConfigEntry) -> bool:
    host: str = entry.data[CONF_HOST]
    client = Fenecon(
        host,
        port=entry.data.get(CONF_PORT, DEFAULT_PORT),
        # None: use the write app when the system has one.
        password=None,
        modbus_port=entry.data.get(CONF_MODBUS_PORT, DEFAULT_MODBUS_PORT) or None,
        session=async_get_clientsession(hass),
    )
    try:
        system = await client.discover()
    except FeneconAuthError as err:
        await client.close()
        raise ConfigEntryError(str(err)) from err
    except FeneconError as err:
        await client.close()
        raise ConfigEntryNotReady(str(err)) from err

    rest = RestCoordinator(
        hass, entry, client, entry.options.get(CONF_SCAN_SLOW, DEFAULT_SCAN_SLOW)
    )
    modbus: ModbusCoordinator | None = None
    if client.modbus_addresses:
        modbus = ModbusCoordinator(
            hass, entry, client, entry.options.get(CONF_SCAN_FAST, DEFAULT_SCAN_FAST)
        )
        await modbus.async_refresh()
        if not modbus.last_update_success:
            # The table was readable but its values are not: REST covers them.
            await modbus.async_shutdown()
            modbus = None

    control = Control(hass, entry, client, system)
    # Settings are changed through JSON-RPC, which only the REST write app offers.
    settings = plan_settings(system, system.factories) if system.write_access else []
    entry.runtime_data = FeneconData(client, system, rest, modbus, control, settings)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        manufacturer=MANUFACTURER,
        model="FEMS",
        name=entry.title,
        sw_version=system.version,
        configuration_url=f"http://{host}",
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: FeneconConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: FeneconConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        # FEMS takes over again once its API timeout has passed.
        await entry.runtime_data.control.release()
        await entry.runtime_data.client.close()
    return unloaded
