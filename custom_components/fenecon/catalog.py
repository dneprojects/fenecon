"""Which channels become which entities. Free of Home Assistant imports.

``plan()`` turns the discovered components into entity plans: channels listed
here get a translated, typed sensor; all others only appear when the user asks
for diagnostic channels, and then disabled.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from aiofenecon import Component, Kind

# OpenEMS unit symbol -> (Home Assistant unit, factor)
UNITS: dict[str, tuple[str, float]] = {
    "W": ("W", 1),
    "mW": ("mW", 1),
    "kW": ("kW", 1),
    "VA": ("VA", 1),
    "var": ("var", 1),
    "Wh": ("Wh", 1),
    "kWh": ("kWh", 1),
    "Wh_Σ": ("Wh", 1),
    "V": ("V", 1),
    "mV": ("mV", 1),
    "A": ("A", 1),
    "mA": ("mA", 1),
    "%": ("%", 1),
    "Hz": ("Hz", 1),
    "mHz": ("Hz", 0.001),
    "C": ("°C", 1),
    "dC": ("°C", 0.1),
    "sec": ("s", 1),
    "sec_Σ": ("s", 1),
    "ms": ("ms", 1),
}
_CLASS_BY_UNIT = {
    "W": "power",
    "mW": "power",
    "kW": "power",
    "VA": "apparent_power",
    "var": "reactive_power",
    "Wh": "energy",
    "kWh": "energy",
    "V": "voltage",
    "mV": "voltage",
    "A": "current",
    "mA": "current",
    "Hz": "frequency",
    "°C": "temperature",
}

STATE = {0: "ok", 1: "info", 2: "warning", 3: "fault"}
GRID_MODE = {1: "on_grid", 2: "off_grid"}
EVCS_STATUS = {
    0: "starting",
    1: "not_ready",
    2: "ready",
    3: "charging",
    4: "error",
    5: "rejected",
    6: "energy_limit_reached",
    7: "finished",
}


@dataclass(frozen=True, slots=True)
class Spec:
    channel: str
    unit: str = ""  # OpenEMS unit, used when the system reports none (Modbus)
    device_class: str | None = None
    state_class: str | None = "measurement"
    enabled: bool = True
    diagnostic: bool = False
    options: dict[int, str] | None = None


def _power(channel: str, **kw: Any) -> Spec:
    return Spec(channel, "W", "power", **kw)


def _energy(channel: str, **kw: Any) -> Spec:
    return Spec(channel, "Wh", "energy", "total_increasing", **kw)


def _enum(channel: str, options: dict[int, str], **kw: Any) -> Spec:
    return Spec(channel, "", "enum", None, options=options, **kw)


_STATE = _enum("State", STATE, diagnostic=True)
_OFF = {"enabled": False}

_METER = (
    _power("ActivePower"),
    _power("ActivePowerL1", **_OFF),
    _power("ActivePowerL2", **_OFF),
    _power("ActivePowerL3", **_OFF),
    _energy("ActiveProductionEnergy"),
    _energy("ActiveConsumptionEnergy"),
    Spec("VoltageL1", "mV", "voltage", **_OFF),
    Spec("VoltageL2", "mV", "voltage", **_OFF),
    Spec("VoltageL3", "mV", "voltage", **_OFF),
    Spec("CurrentL1", "mA", "current", **_OFF),
    Spec("CurrentL2", "mA", "current", **_OFF),
    Spec("CurrentL3", "mA", "current", **_OFF),
    Spec("Frequency", "mHz", "frequency", **_OFF),
    _STATE,
)

CATALOG: dict[Kind, tuple[Spec, ...]] = {
    Kind.SUM: (
        Spec("EssSoc", "%", "battery"),
        _power("EssActivePower"),
        _power("GridActivePower"),
        _power("ProductionActivePower"),
        _power("ProductionAcActivePower", **_OFF),
        _power("ProductionDcActualPower", **_OFF),
        _power("ConsumptionActivePower"),
        _power("EssDischargePower", **_OFF),
        _energy("GridBuyActiveEnergy"),
        _energy("GridSellActiveEnergy"),
        _energy("ProductionActiveEnergy"),
        _energy("ProductionAcActiveEnergy", **_OFF),
        _energy("ProductionDcActiveEnergy", **_OFF),
        _energy("ConsumptionActiveEnergy"),
        _energy("EssActiveChargeEnergy"),
        _energy("EssActiveDischargeEnergy"),
        _energy("EssDcChargeEnergy", **_OFF),
        _energy("EssDcDischargeEnergy", **_OFF),
        _enum("GridMode", GRID_MODE),
        _STATE,
    ),
    Kind.ESS: (
        Spec("Soc", "%", "battery"),
        _power("ActivePower"),
        Spec("ReactivePower", "var", "reactive_power", **_OFF),
        _power("DcDischargePower", **_OFF),
        _power("AllowedChargePower", diagnostic=True),
        _power("AllowedDischargePower", diagnostic=True),
        Spec("Capacity", "Wh", "energy_storage", None, diagnostic=True),
        _energy("ActiveChargeEnergy"),
        _energy("ActiveDischargeEnergy"),
        _enum("GridMode", GRID_MODE, **_OFF),
        _STATE,
    ),
    Kind.BATTERY: (
        Spec("Soc", "%", "battery"),
        Spec("Soh", "%", None, diagnostic=True),
        Spec("Voltage", "V", "voltage"),
        Spec("Current", "A", "current"),
        Spec("Capacity", "Wh", "energy_storage", None, diagnostic=True),
        Spec("MinCellVoltage", "mV", "voltage", diagnostic=True),
        Spec("MaxCellVoltage", "mV", "voltage", diagnostic=True),
        Spec("MinCellTemperature", "C", "temperature", diagnostic=True),
        Spec("MaxCellTemperature", "C", "temperature", diagnostic=True),
        _STATE,
    ),
    Kind.BATTERY_INVERTER: (
        _power("ActivePower"),
        Spec("ReactivePower", "var", "reactive_power", **_OFF),
        _energy("ActiveChargeEnergy", **_OFF),
        _energy("ActiveDischargeEnergy", **_OFF),
        _STATE,
    ),
    Kind.CHARGER: (
        _power("ActualPower"),
        _energy("ActualEnergy"),
        Spec("Voltage", "mV", "voltage", **_OFF),
        Spec("Current", "mA", "current", **_OFF),
        _STATE,
    ),
    Kind.METER: _METER,
    Kind.PV_INVERTER: (*_METER, _power("ActivePowerLimit", diagnostic=True)),
    Kind.EVCS: (
        _power("ChargePower"),
        _enum("Status", EVCS_STATUS),
        Spec("EnergySession", "Wh", "energy", "total"),
        _energy("ActiveConsumptionEnergy"),
        Spec("Phases", "", None, None, diagnostic=True),
        _STATE,
    ),
}

# Components without a device of their own: their entities sit on the hub.
HUB_KINDS = frozenset({Kind.SUM, Kind.META, Kind.SYSTEM, Kind.CONTROLLER})

_SNAKE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def snake(name: str) -> str:
    """``ActivePowerL1`` -> ``active_power_l1`` (translation keys, unique ids)."""
    return _SNAKE.sub("_", name).lower()


@dataclass(frozen=True, slots=True)
class Plan:
    """One sensor to create."""

    component: str
    channel: str
    kind: Kind
    on_hub: bool
    unit: str | None
    factor: float
    device_class: str | None
    state_class: str | None
    enabled: bool
    diagnostic: bool
    options: dict[int, str] | None
    translated: bool  # False: a generic channel, named by its channel id

    @property
    def address(self) -> str:
        return f"{self.component}/{self.channel}"

    @property
    def translation_key(self) -> str:
        return snake(self.channel)

    def convert(self, raw: Any) -> Any:
        """Turn a raw channel value into the sensor state; unknown stays None."""
        if raw is None:
            return None
        if self.options is not None:
            return self.options.get(raw) if isinstance(raw, int) else None
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            return raw if self.unit is None else None
        return raw * self.factor if self.factor != 1 else raw


def _unit(openems_unit: str) -> tuple[str | None, float]:
    if not openems_unit:
        return None, 1
    return UNITS.get(openems_unit, (openems_unit, 1))


def _generic(component: Component, name: str, reported_unit: str, value_type: str) -> Plan:
    unit, factor = _unit(reported_unit)
    numeric = value_type in ("INTEGER", "LONG", "FLOAT", "DOUBLE", "SHORT")
    device_class = _CLASS_BY_UNIT.get(unit or "") if numeric else None
    state_class = None
    if numeric:
        cumulative = reported_unit.endswith("_Σ") or name.endswith("Energy")
        state_class = "total_increasing" if cumulative else "measurement"
    return Plan(
        component.id, name, component.kind, component.kind in HUB_KINDS,
        unit if numeric else None, factor, device_class, state_class,
        enabled=False, diagnostic=True, options=None, translated=False,
    )  # fmt: skip


def plan(components: Iterable[Component], *, diagnostics: bool = False) -> list[Plan]:
    """Entity plans for the given components."""
    plans: list[Plan] = []
    for component in components:
        specs = {spec.channel: spec for spec in CATALOG.get(component.kind, ())}
        for name, channel in component.channels.items():
            if not channel.readable:
                continue
            spec = specs.get(name)
            if spec is None:
                if diagnostics and not name.startswith("_Property"):
                    plans.append(_generic(component, name, channel.unit, channel.type))
                continue
            unit, factor = _unit(channel.unit or spec.unit)
            plans.append(
                Plan(
                    component.id,
                    name,
                    component.kind,
                    component.kind in HUB_KINDS,
                    unit,
                    factor,
                    spec.device_class,
                    spec.state_class,
                    spec.enabled,
                    spec.diagnostic,
                    spec.options,
                    translated=True,
                )
            )
    return plans


def translation_keys() -> set[str]:
    """Every entity translation key the catalog can produce."""
    return {snake(spec.channel) for specs in CATALOG.values() for spec in specs}


def enum_states() -> dict[str, set[str]]:
    """Enum sensors with their states, by translation key."""
    states: dict[str, set[str]] = {}
    for specs in CATALOG.values():
        for spec in specs:
            if spec.options is not None:
                states.setdefault(snake(spec.channel), set()).update(spec.options.values())
    return states
