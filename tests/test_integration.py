"""Home Assistant tests: set-up flow, devices, sensors (library faked at its edge)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from aiofenecon import FeneconConnectionError, FeneconNotFoundError, PowerHold, build_system
from aiofenecon.rest import Channel
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.fenecon.const import DOMAIN

INVENTORY = [
    Channel("_sum", "EssSoc", "INTEGER", "RO", "%", value=57),
    Channel("_sum", "GridActivePower", "INTEGER", "RO", "W", value=-1200),
    Channel("_meta", "Version", "STRING", "RO", "", value="2026.11.3"),
    Channel("ess0", "ActivePower", "INTEGER", "RO", "W", value=800),
    Channel("meter0", "ActivePower", "INTEGER", "RO", "W", value=None),
    Channel("meter0", "Frequency", "INTEGER", "RO", "mHz", value=50000),
    Channel("evcs0", "ChargePower", "INTEGER", "RO", "W", value=0),
    Channel("ctrlEmergencyCapacityReserve0", "_PropertyReserveSoc", "INTEGER", "RO", "", value=10),
]
USER_INPUT = {"host": "192.168.1.50", "port": 80, "modbus_port": 502}


def device_of(hass: HomeAssistant, entry: Any, identifier: str) -> dr.DeviceEntry:
    """The entry's device with this identifier (works across registry API versions)."""
    for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
        if (DOMAIN, identifier) in device.identifiers:
            return device
    raise AssertionError(f"no device {identifier}")


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations: None) -> None:
    return


class FakeFenecon:
    """Stands in for aiofenecon.Fenecon: REST only, or with Modbus for _sum."""

    modbus_values: dict[str, Any] | None = None
    # None: no write app. Otherwise the edge config JSON-RPC would return.
    edge_config: dict[str, Any] | None = None
    write_error: Exception | None = None

    def __init__(self, host: str, **kwargs: Any) -> None:
        self.host = host
        self.system = None
        self.rest_reads: list[list[str]] = []
        self.writes: list[tuple[str, str, float]] = []
        self.config_writes: list[tuple[str, dict[str, Any]]] = []
        self.closed = False

    async def discover(self):
        self.system = build_system(INVENTORY, self.edge_config)
        return self.system

    def power_hold(self, component: str = "ess0", *, interval: float = 30.0) -> PowerHold:
        async def write(channel: str, watts: float) -> None:
            if self.write_error is not None:
                raise self.write_error
            self.writes.append((component, channel, watts))

        return PowerHold(write, interval=interval)

    @property
    def modbus_addresses(self) -> set[str]:
        return set(self.modbus_values or ())

    async def read_modbus(self) -> dict[str, Any]:
        assert self.modbus_values is not None
        return dict(self.modbus_values)

    async def read_rest(self, addresses):
        self.rest_reads.append(sorted(addresses))
        known = {c.address: c for c in INVENTORY}
        return {a: known[a] for a in addresses if a in known}

    async def update_config(self, component: str, **properties: Any) -> None:
        if self.write_error is not None:
            raise self.write_error
        self.config_writes.append((component, properties))

    async def close(self) -> None:
        self.closed = True


async def _setup(
    hass: HomeAssistant,
    modbus: dict[str, Any] | None = None,
    edge_config: dict[str, Any] | None = None,
    **options: Any,
):
    FakeFenecon.modbus_values = modbus
    FakeFenecon.edge_config = edge_config
    FakeFenecon.write_error = None
    entry = MockConfigEntry(
        domain=DOMAIN, data=USER_INPUT, unique_id="fems123", title="fems123", options=options
    )
    entry.add_to_hass(hass)
    with patch("custom_components.fenecon.Fenecon", FakeFenecon):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        # The REST coordinator fetches shortly after the entities registered.
        from datetime import timedelta

        from homeassistant.util import dt as dt_util

        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
    return entry


async def test_flow_creates_entry(hass: HomeAssistant) -> None:
    with (
        patch("custom_components.fenecon.config_flow.RestClient") as rest,
        patch("custom_components.fenecon.async_setup_entry", return_value=True),
    ):
        rest.return_value.read_value = AsyncMock(return_value=0)
        rest.return_value.read_many = AsyncMock(
            return_value={"_host/Hostname": Channel("_host", "Hostname", value="fems4711")}
        )
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "fems4711"
    assert result["result"].unique_id == "fems4711"


@pytest.mark.parametrize(
    ("error", "key"),
    [(FeneconConnectionError("x"), "cannot_connect"), (FeneconNotFoundError("x"), "not_fems")],
)
async def test_flow_errors(hass: HomeAssistant, error: Exception, key: str) -> None:
    with patch("custom_components.fenecon.config_flow.RestClient") as rest:
        rest.return_value.read_value = AsyncMock(side_effect=error)
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": key}


async def test_flow_same_system_twice(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, data=USER_INPUT, unique_id="192.168.1.50").add_to_hass(hass)
    with patch("custom_components.fenecon.config_flow.RestClient") as rest:
        rest.return_value.read_value = AsyncMock(return_value=0)
        rest.return_value.read_many = AsyncMock(return_value={})
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )
    assert result["type"] is FlowResultType.ABORT


async def test_setup_rest_only(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED
    client = entry.runtime_data.client
    # Only enabled entities are polled: the disabled frequency is not requested.
    assert client.rest_reads[-1] == [
        "_sum/EssSoc", "_sum/GridActivePower", "ess0/ActivePower", "evcs0/ChargePower",
        "meter0/ActivePower",
    ]  # fmt: skip

    registry = er.async_get(hass)
    soc = registry.async_get_entity_id("sensor", DOMAIN, "fems123__sum/EssSoc")
    assert soc and hass.states.get(soc).state == "57"
    meter = registry.async_get_entity_id("sensor", DOMAIN, "fems123_meter0/ActivePower")
    # No measurement is 'unknown', never 0 W.
    assert hass.states.get(meter).state == "unknown"
    frequency = registry.async_get_entity_id("sensor", DOMAIN, "fems123_meter0/Frequency")
    assert registry.async_get(frequency).disabled

    hub = device_of(hass, entry, entry.entry_id)
    assert hub.sw_version == "2026.11.3"
    ess = device_of(hass, entry, f"{entry.entry_id}_ess0")
    assert ess.via_device_id == hub.id
    assert registry.async_get(soc).device_id == hub.id

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert client.closed


async def test_setup_with_modbus(hass: HomeAssistant) -> None:
    entry = await _setup(hass, modbus={"_sum/EssSoc": 61, "_sum/GridActivePower": None})
    client = entry.runtime_data.client
    registry = er.async_get(hass)
    soc = registry.async_get_entity_id("sensor", DOMAIN, "fems123__sum/EssSoc")
    assert hass.states.get(soc).state == "61"
    grid = registry.async_get_entity_id("sensor", DOMAIN, "fems123__sum/GridActivePower")
    assert hass.states.get(grid).state == "unknown"
    # Sum values come over Modbus and are not asked again over REST.
    assert client.rest_reads[-1] == ["ess0/ActivePower", "evcs0/ChargePower", "meter0/ActivePower"]


async def test_not_ready_when_unreachable(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT, unique_id="fems123")
    entry.add_to_hass(hass)

    class Down(FakeFenecon):
        async def discover(self):
            raise FeneconConnectionError("down")

    with patch("custom_components.fenecon.Fenecon", Down):
        assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
