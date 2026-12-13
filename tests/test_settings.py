"""Home Assistant tests: controller settings as number, select, switch, time."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from aiofenecon import FeneconConnectionError
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.fenecon.const import DOMAIN

from .test_integration import FakeFenecon, _setup

EDGE = {
    "components": {
        "ess0": {"factoryId": "Ess.Generic.ManagedSymmetric"},
        "ctrlEmergencyCapacityReserve0": {
            "factoryId": "Controller.Ess.EmergencyCapacityReserve",
            "properties": {"ess.id": "ess0", "reserveSoc": 10, "isReserveSocEnabled": True},
        },
        "ctrlGridOptimizedCharge0": {
            "factoryId": "Controller.Ess.GridOptimizedCharge",
            "properties": {"ess.id": "ess0", "mode": "AUTOMATIC", "manualTargetTime": "17:00"},
        },
        "ctrlEssTimeOfUseTariff0": {
            "factoryId": "Controller.Ess.Time-Of-Use-Tariff",
            "properties": {"ess.id": "ess0", "mode": "AUTOMATIC"},
        },
        "ctrlEvcs0": {
            "factoryId": "Controller.Evcs",
            "properties": {"evcs.id": "evcs0", "chargeMode": "FORCE_CHARGE"},
        },
    }
}


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations: None) -> None:
    return


def _entity(hass: HomeAssistant, platform: str, suffix: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"fems123_{suffix}")
    assert entity_id, suffix
    return entity_id


async def _call(
    hass: HomeAssistant, domain: str, service: str, entity_id: str, **data: Any
) -> None:
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)


async def test_no_settings_without_write_app(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert entry.runtime_data.settings == []
    registry = er.async_get(hass)
    assert not [e for e in registry.entities.values() if e.domain in ("number", "switch", "time")]


async def test_settings_sit_on_the_device_they_act_on(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=EDGE)
    registry, devices = er.async_get(hass), dr.async_get(hass)
    ess = devices.async_get_device({(DOMAIN, f"{entry.entry_id}_ess0")})
    evcs = devices.async_get_device({(DOMAIN, f"{entry.entry_id}_evcs0")})
    reserve = _entity(hass, "number", "ctrlEmergencyCapacityReserve0_reserve_soc")
    assert registry.async_get(reserve).device_id == ess.id
    charge = _entity(hass, "select", "ctrlEvcs0_charge_mode")
    assert registry.async_get(charge).device_id == evcs.id
    # The value comes from the mirror channel the system reports.
    assert float(hass.states.get(reserve).state) == 10
    assert hass.states.get(charge).state == "force_charge"
    assert (
        hass.states.get(
            _entity(hass, "switch", "ctrlEmergencyCapacityReserve0_is_reserve_soc_enabled")
        ).state
        == "on"
    )
    assert (
        hass.states.get(_entity(hass, "time", "ctrlGridOptimizedCharge0_manual_target_time")).state
        == "17:00:00"
    )


async def test_write_each_kind(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=EDGE)
    client: FakeFenecon = entry.runtime_data.client

    reserve = _entity(hass, "number", "ctrlEmergencyCapacityReserve0_reserve_soc")
    await _call(hass, "number", "set_value", reserve, value=25)
    assert client.config_writes[-1] == ("ctrlEmergencyCapacityReserve0", {"reserveSoc": 25})
    # Shown at once, not only after the next poll.
    assert float(hass.states.get(reserve).state) == 25

    charge = _entity(hass, "select", "ctrlEvcs0_charge_mode")
    await _call(hass, "select", "select_option", charge, option="excess_power")
    # FEMS gets its own spelling back.
    assert client.config_writes[-1] == ("ctrlEvcs0", {"chargeMode": "EXCESS_POWER"})
    assert hass.states.get(charge).state == "excess_power"

    enabled = _entity(hass, "switch", "ctrlEmergencyCapacityReserve0_is_reserve_soc_enabled")
    await _call(hass, "switch", "turn_off", enabled)
    assert client.config_writes[-1] == (
        "ctrlEmergencyCapacityReserve0",
        {"isReserveSocEnabled": False},
    )
    assert hass.states.get(enabled).state == "off"

    target = _entity(hass, "time", "ctrlGridOptimizedCharge0_manual_target_time")
    await _call(hass, "time", "set_value", target, time="15:30:00")
    assert client.config_writes[-1] == ("ctrlGridOptimizedCharge0", {"manualTargetTime": "15:30"})


async def test_unchanged_value_is_not_written(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=EDGE)
    client: FakeFenecon = entry.runtime_data.client
    await _call(
        hass,
        "number",
        "set_value",
        _entity(hass, "number", "ctrlEmergencyCapacityReserve0_reserve_soc"),
        value=10,
    )
    await _call(
        hass,
        "select",
        "select_option",
        _entity(hass, "select", "ctrlEvcs0_charge_mode"),
        option="force_charge",
    )
    await _call(
        hass,
        "switch",
        "turn_on",
        _entity(hass, "switch", "ctrlEmergencyCapacityReserve0_is_reserve_soc_enabled"),
    )
    assert client.config_writes == []


async def test_rapid_changes_are_refused(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=EDGE)
    client: FakeFenecon = entry.runtime_data.client
    reserve = _entity(hass, "number", "ctrlEmergencyCapacityReserve0_reserve_soc")
    await _call(hass, "number", "set_value", reserve, value=20)
    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, "number", "set_value", reserve, value=30)
    assert error.value.translation_key == "setting_too_often"
    assert len(client.config_writes) == 1 and float(hass.states.get(reserve).state) == 20
    # Another setting is not blocked, and after the pause this one works again.
    await _call(
        hass,
        "select",
        "select_option",
        _entity(hass, "select", "ctrlEvcs0_charge_mode"),
        option="excess_power",
    )
    with patch("custom_components.fenecon.control.MIN_SETTING_INTERVAL", 0):
        await _call(hass, "number", "set_value", reserve, value=30)
    assert len(client.config_writes) == 3


async def test_failed_write_keeps_the_old_value(hass: HomeAssistant) -> None:
    await _setup(hass, edge_config=EDGE)
    reserve = _entity(hass, "number", "ctrlEmergencyCapacityReserve0_reserve_soc")
    FakeFenecon.write_error = FeneconConnectionError("down")
    with pytest.raises(HomeAssistantError) as error:
        await _call(hass, "number", "set_value", reserve, value=40)
    assert error.value.translation_key == "write_failed"
    assert float(hass.states.get(reserve).state) == 10
    # A failed attempt does not start the waiting time.
    FakeFenecon.write_error = None
    await _call(hass, "number", "set_value", reserve, value=40)
    assert float(hass.states.get(reserve).state) == 40


async def test_switching_a_controller_off_clears_the_hint(hass: HomeAssistant) -> None:
    from homeassistant.helpers import issue_registry as ir

    entry = await _setup(hass, edge_config=EDGE)
    issue_id = f"competing_{entry.entry_id}"
    await _call(
        hass, "select", "select_option", _entity(hass, "select", "control_mode"), option="external"
    )
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue.translation_placeholders == {
        "controllers": "ctrlEssTimeOfUseTariff0, ctrlGridOptimizedCharge0"
    }
    await _call(
        hass,
        "select",
        "select_option",
        _entity(hass, "select", "ctrlEssTimeOfUseTariff0_mode"),
        option="off",
    )
    await _call(
        hass,
        "select",
        "select_option",
        _entity(hass, "select", "ctrlGridOptimizedCharge0_mode"),
        option="off",
    )
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
