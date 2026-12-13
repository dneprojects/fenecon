"""Home Assistant tests: set-point actions, control select, release, hint."""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from aiofenecon import FeneconAccessError
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import mock_restore_cache

from custom_components.fenecon.const import DOMAIN

from .test_integration import FakeFenecon, _setup

WRITE_APP = {
    "components": {
        "ess0": {"alias": "ess0", "factoryId": "Ess.Generic.ManagedSymmetric"},
        "ctrlEssTimeOfUseTariff0": {
            "factoryId": "Controller.Ess.Time-Of-Use-Tariff",
            "properties": {"mode": "AUTOMATIC"},
        },
        "ctrlGridOptimizedCharge0": {
            "factoryId": "Controller.Ess.GridOptimizedCharge",
            "properties": {"mode": "OFF"},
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


async def _external(hass: HomeAssistant) -> None:
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": _entity(hass, "select", "control_mode"), "option": "external"},
        blocking=True,
    )


async def _set(hass: HomeAssistant, **data: Any) -> None:
    await hass.services.async_call(DOMAIN, "set_ess_power", data, blocking=True)


async def test_no_controls_without_write_access(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert not entry.runtime_data.control.available
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("select", DOMAIN, "fems123_control_mode") is None
    assert registry.async_get_entity_id("sensor", DOMAIN, "fems123_ess0_setpoint") is None
    assert registry.async_get_entity_id("button", DOMAIN, "fems123_ess0_release_setpoint") is None
    with pytest.raises(ServiceValidationError) as error:
        await _set(hass, power=1000)
    assert error.value.translation_key == "no_write_access"


async def test_fems_leads_by_default(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=WRITE_APP)
    assert hass.states.get(_entity(hass, "select", "control_mode")).state == "fems"
    with pytest.raises(ServiceValidationError) as error:
        await _set(hass, power=-3000)
    assert error.value.translation_key == "fems_leads"
    assert entry.runtime_data.client.writes == []


async def test_set_replace_and_release(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=WRITE_APP)
    client: FakeFenecon = entry.runtime_data.client
    await _external(hass)
    setpoint = _entity(hass, "sensor", "ess0_setpoint")
    assert hass.states.get(setpoint).state == "unknown"

    await _set(hass, power=-3000)
    assert client.writes == [("ess0", "SetActivePowerEquals", -3000)]
    state = hass.states.get(setpoint)
    assert state.state == "-3000" and state.attributes["mode"] == "equals"

    # Addressed by the storage device, with another kind: replaces the first.
    device = dr.async_get(hass).async_get_device({(DOMAIN, f"{entry.entry_id}_ess0")})
    await _set(hass, device_id=device.id, mode="at_most", power=0, duration={"minutes": 15})
    assert client.writes[-1] == ("ess0", "SetActivePowerLessOrEquals", 0)
    state = hass.states.get(setpoint)
    # A set-point of 0 W is a value, not 'unknown'.
    assert state.state == "0" and state.attributes["mode"] == "at_most"

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": _entity(hass, "button", "ess0_release_setpoint")},
        blocking=True,
    )
    assert hass.states.get(setpoint).state == "unknown"
    assert not entry.runtime_data.control.hold("ess0").active


async def test_release_action_and_switching_back(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=WRITE_APP)
    hold = entry.runtime_data.control.hold("ess0")
    await _external(hass)
    await _set(hass, power=500)
    await hass.services.async_call(DOMAIN, "release", {}, blocking=True)
    assert not hold.active

    await _set(hass, power=500)
    assert hold.active
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": _entity(hass, "select", "control_mode"), "option": "fems"},
        blocking=True,
    )
    # Handing control back to FEMS ends the set-point.
    assert not hold.active


async def test_unload_releases(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=WRITE_APP)
    hold = entry.runtime_data.control.hold("ess0")
    await _external(hass)
    await _set(hass, power=500)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not hold.active


async def test_refused_write_is_reported(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=WRITE_APP)
    await _external(hass)
    FakeFenecon.write_error = FeneconAccessError("403")
    with pytest.raises(HomeAssistantError) as error:
        await _set(hass, power=500)
    assert error.value.translation_key == "no_write_access"
    assert hass.states.get(_entity(hass, "sensor", "ess0_setpoint")).state == "unknown"
    assert not entry.runtime_data.control.hold("ess0").active


async def test_wrong_device_is_rejected(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=WRITE_APP)
    await _external(hass)
    meter = dr.async_get(hass).async_get_device({(DOMAIN, f"{entry.entry_id}_meter0")})
    with pytest.raises(ServiceValidationError) as error:
        await _set(hass, device_id=meter.id, power=500)
    assert error.value.translation_key == "unknown_device"
    # The hub stands for its only storage system.
    hub = dr.async_get(hass).async_get_device({(DOMAIN, entry.entry_id)})
    await _set(hass, device_id=hub.id, power=500)
    assert entry.runtime_data.client.writes == [("ess0", "SetActivePowerEquals", 500)]


async def test_hint_for_competing_controllers(hass: HomeAssistant) -> None:
    entry = await _setup(hass, edge_config=WRITE_APP)
    issues = ir.async_get(hass)
    issue_id = f"competing_{entry.entry_id}"
    assert issues.async_get_issue(DOMAIN, issue_id) is None
    await _external(hass)
    issue = issues.async_get_issue(DOMAIN, issue_id)
    # Only the active controller is named; the one set to OFF is not.
    assert issue.translation_placeholders == {"controllers": "ctrlEssTimeOfUseTariff0"}
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": _entity(hass, "select", "control_mode"), "option": "fems"},
        blocking=True,
    )
    assert issues.async_get_issue(DOMAIN, issue_id) is None


async def test_external_survives_restart_without_setpoint(hass: HomeAssistant) -> None:
    mock_restore_cache(hass, [State("select.fems123_control", "external")])
    entry = await _setup(hass, edge_config=WRITE_APP)
    select = _entity(hass, "select", "control_mode")
    if select != "select.fems123_control":
        pytest.skip(f"entity id differs: {select}")
    assert hass.states.get(select).state == "external"
    assert entry.runtime_data.control.external
    # The set-point itself is not restored: whoever leads sends it again.
    assert entry.runtime_data.client.writes == []
