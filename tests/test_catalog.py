"""Pure tests: entity planning and translations (no Home Assistant needed)."""

from __future__ import annotations

import json
from pathlib import Path

from aiofenecon import Kind, build_system
from aiofenecon.rest import Channel

import pure_loader

catalog = pure_loader.pure("catalog")
settings = pure_loader.pure("settings")
PKG = Path(__file__).resolve().parent.parent / "custom_components" / "fenecon"


def _system():
    return build_system(
        [
            Channel("_sum", "EssSoc", "INTEGER", "RO", "%", value=57),
            Channel("_sum", "GridMode", "INTEGER", "RO", "", value=1),
            Channel("ess0", "ActivePower", "INTEGER", "RO", "W"),
            Channel("ess0", "SetActivePowerEquals", "INTEGER", "WO", "W"),
            Channel("meter0", "Frequency", "INTEGER", "RO", "mHz"),
            Channel("meter0", "VoltageL1", "INTEGER", "RO", "mV"),
            Channel("battery0", "Tower0Cell007Voltage", "INTEGER", "RO", "mV"),
            Channel("battery0", "Soc", "INTEGER", "RO", "%"),
            Channel("ctrlEvcs0", "_PropertyChargeMode", "STRING", "RO", ""),
            Channel("ctrlEvcs0", "AwaitingHysteresis", "BOOLEAN", "RO", ""),
            Channel("_cycle", "MeasuredCycleTime", "LONG", "RO", "ms"),
        ]
    )


def test_plan_default_only_catalog_channels() -> None:
    plans = {p.address: p for p in catalog.plan(_system().components.values())}
    assert set(plans) == {
        "_sum/EssSoc", "_sum/GridMode", "ess0/ActivePower",
        "meter0/Frequency", "meter0/VoltageL1", "battery0/Soc",
    }  # fmt: skip
    assert plans["_sum/EssSoc"].on_hub and not plans["ess0/ActivePower"].on_hub
    assert plans["_sum/EssSoc"].device_class == "battery"
    assert not plans["meter0/Frequency"].enabled
    assert all(p.translated for p in plans.values())


def test_plan_with_diagnostics_adds_disabled_generics() -> None:
    plans = {p.address: p for p in catalog.plan(_system().components.values(), diagnostics=True)}
    cell = plans["battery0/Tower0Cell007Voltage"]
    assert not cell.enabled and cell.diagnostic and not cell.translated
    assert (cell.unit, cell.device_class, cell.state_class) == ("mV", "voltage", "measurement")
    assert plans["_cycle/MeasuredCycleTime"].on_hub
    # A boolean has no unit and no state class.
    flag = plans["ctrlEvcs0/AwaitingHysteresis"]
    assert flag.unit is None and flag.state_class is None and flag.convert(True) is True
    # Settings and write-only set-points never become sensors.
    assert "ctrlEvcs0/_PropertyChargeMode" not in plans
    assert "ess0/SetActivePowerEquals" not in plans


def test_convert() -> None:
    plans = {p.address: p for p in catalog.plan(_system().components.values())}
    assert plans["meter0/Frequency"].unit == "Hz"
    assert plans["meter0/Frequency"].convert(50020) == 50.02
    assert plans["_sum/GridMode"].convert(2) == "off_grid"
    assert plans["_sum/GridMode"].convert(0) is None  # undefined enum value
    # Unknown stays unknown; a real zero stays zero.
    assert plans["ess0/ActivePower"].convert(None) is None
    assert plans["ess0/ActivePower"].convert(0) == 0


def test_modbus_channel_without_reported_unit_uses_catalog_unit() -> None:
    system = build_system([Channel("_sum", "GridActivePower", "INTEGER", "RO", "")])
    (item,) = catalog.plan(system.components.values())
    assert (item.unit, item.device_class) == ("W", "power")


def test_snake() -> None:
    assert catalog.snake("ActivePowerL1") == "active_power_l1"
    assert catalog.snake("EssSoc") == "ess_soc"
    assert catalog.snake("ProductionDcActualPower") == "production_dc_actual_power"


def test_translations_cover_catalog() -> None:
    for name in ("strings.json", "translations/en.json", "translations/de.json"):
        data = json.loads((PKG / name).read_text(encoding="utf-8"))
        sensors = data["entity"]["sensor"]
        assert set(sensors) == catalog.translation_keys(), name
        for key, states in catalog.enum_states().items():
            assert set(sensors[key]["state"]) == states, (name, key)
        for platform in ("number", "select", "switch", "time"):
            expected = settings.translation_keys(platform)
            if platform == "select":
                expected = expected | {"control_mode"}
            if platform == "number":
                expected = expected | {"setpoint", "setpoint_timeout"}
            assert set(data["entity"][platform]) == expected, (name, platform)
        for key, states in settings.select_states().items():
            assert set(data["entity"]["select"][key]["state"]) == states, (name, key)
        hub = {Kind.SUM, Kind.META, Kind.SYSTEM, Kind.CONTROLLER}
        assert set(data["device"]) == {k.value for k in Kind if k not in hub}, name


def _controllers(edge: dict | None = None):
    inventory = [
        Channel("ess0", "Soc", "INTEGER", "RO", "%"),
        Channel("evcs0", "ChargePower", "INTEGER", "RO", "W"),
        Channel("ctrlEmergencyCapacityReserve0", "_PropertyReserveSoc", value=10),
        Channel("ctrlEmergencyCapacityReserve0", "_PropertyEssId", value="ess0"),
        Channel("ctrlEvcs0", "_PropertyChargeMode", value="FORCE_CHARGE"),
        Channel("ctrlEvcsCluster0", "_PropertyChargeMode", value="X"),
        Channel("ctrlBalancing0", "_PropertyMode", value="X"),
    ]
    return build_system(inventory, edge)


def test_property_channel() -> None:
    assert settings.property_channel("reserveSoc") == "_PropertyReserveSoc"
    assert settings.property_channel("ess.id") == "_PropertyEssId"


def test_settings_from_mirror_channels_only() -> None:
    found = {s.unique_suffix: s for s in settings.plan_settings(_controllers())}
    # Only properties the system reports are offered; unknown controllers are ignored.
    assert set(found) == {"ctrlEmergencyCapacityReserve0_reserve_soc", "ctrlEvcs0_charge_mode"}
    reserve = found["ctrlEmergencyCapacityReserve0_reserve_soc"]
    assert reserve.device == "ess0" and reserve.initial == 10
    assert reserve.address == "ctrlEmergencyCapacityReserve0/_PropertyReserveSoc"
    assert reserve.translation_key == "reserve_reserve_soc"
    charge = found["ctrlEvcs0_charge_mode"]
    # The target of the controller is unknown here: the setting sits on the hub.
    assert charge.device is None
    assert charge.options == ("FORCE_CHARGE", "EXCESS_POWER")


def test_settings_with_edge_config() -> None:
    edge = {
        "components": {
            "ctrlEvcs0": {
                "factoryId": "Controller.Evcs",
                "properties": {"evcs.id": "evcs0", "chargeMode": "SMART", "enabledCharging": True},
            },
            "ctrlGridOptimizedCharge0": {
                "factoryId": "Controller.Ess.GridOptimizedCharge",
                "properties": {"ess.id": "ess0", "mode": "AUTOMATIC", "manualTargetTime": "17:00"},
            },
        },
        "factories": {
            "Controller.Ess.GridOptimizedCharge": {
                "properties": [
                    {
                        "id": "mode",
                        "schema": {"options": [{"value": "OFF"}, {"value": "AUTOMATIC"}]},
                    }
                ]
            }
        },
    }
    system = _controllers(edge)
    found = {s.unique_suffix: s for s in settings.plan_settings(system, system.factories)}
    charge = found["ctrlEvcs0_charge_mode"]
    assert charge.device == "evcs0"
    # A value the catalog does not know stays selectable.
    assert charge.options == ("FORCE_CHARGE", "EXCESS_POWER", "SMART")
    assert found["ctrlEvcs0_enabled_charging"].initial is True
    # The system's own option list wins over the built-in one.
    assert found["ctrlGridOptimizedCharge0_mode"].options == ("OFF", "AUTOMATIC")
    assert found["ctrlGridOptimizedCharge0_manual_target_time"].spec.platform == "time"
    assert found["ctrlGridOptimizedCharge0_mode"].address is None
