"""Controller settings that become entities. Free of Home Assistant imports.

A setting is a configuration property of a FEMS controller. Its current value is
read from the ``_Property…`` channel of the controller; changing it goes through
``updateComponentConfig`` and therefore needs the REST write app.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from aiofenecon import Component, Kind, System

from .catalog import snake


@dataclass(frozen=True, slots=True)
class SettingSpec:
    prop: str
    platform: str  # number | select | switch | time
    options: tuple[str, ...] = ()  # fallback when the system does not list them
    minimum: float = 0
    maximum: float = 100
    step: float = 1
    unit: str | None = None


@dataclass(frozen=True, slots=True)
class Group:
    key: str  # prefix of the translation keys
    pattern: re.Pattern[str]  # matched against "<id> <factory>", lower case
    target: str  # property naming the component the controller acts on
    specs: tuple[SettingSpec, ...]


GROUPS: tuple[Group, ...] = (
    Group(
        "reserve",
        re.compile(r"emergencycapacityreserve"),
        "ess.id",
        (
            SettingSpec("isReserveSocEnabled", "switch"),
            SettingSpec("reserveSoc", "number", minimum=5, maximum=100, unit="%"),
        ),
    ),
    Group(
        "grid_charge",
        re.compile(r"gridoptimizedcharge"),
        "ess.id",
        (
            SettingSpec("mode", "select", ("OFF", "AUTOMATIC", "MANUAL")),
            SettingSpec("manualTargetTime", "time"),
            SettingSpec("delayChargeRiskLevel", "select", ("LOW", "MEDIUM", "HIGH")),
        ),
    ),
    Group(
        "tariff",
        re.compile(r"timeofusetariff|time-of-use-tariff"),
        "ess.id",
        (
            SettingSpec("mode", "select", ("OFF", "AUTOMATIC")),
            SettingSpec("controlMode", "select", ("CHARGE_CONSUMPTION", "DELAY_DISCHARGE")),
        ),
    ),
    Group(
        "evcs",
        re.compile(r"^ctrlevcs\d+ | controller\.evcs$"),
        "evcs.id",
        (
            SettingSpec("enabledCharging", "switch"),
            SettingSpec("chargeMode", "select", ("FORCE_CHARGE", "EXCESS_POWER")),
            SettingSpec("priority", "select", ("CAR", "STORAGE")),
            SettingSpec("forceChargeMinPower", "number", maximum=7360, step=10, unit="W"),
            SettingSpec("defaultChargeMinPower", "number", maximum=22080, step=10, unit="W"),
            SettingSpec("energySessionLimit", "number", maximum=100000, step=100, unit="Wh"),
        ),
    ),
)


def property_channel(prop: str) -> str:
    """``reserveSoc`` -> ``_PropertyReserveSoc``, ``ess.id`` -> ``_PropertyEssId``."""
    parts = re.split(r"[._]", prop)
    return "_Property" + "".join(part[:1].upper() + part[1:] for part in parts if part)


@dataclass(frozen=True, slots=True)
class Setting:
    component: str  # the controller
    group: str
    spec: SettingSpec
    # Component whose device shows the setting; None puts it on the hub.
    device: str | None
    options: tuple[str, ...]
    # Address of the channel mirroring the property, if the system has it.
    address: str | None
    initial: Any

    @property
    def translation_key(self) -> str:
        return f"{self.group}_{snake(self.spec.prop)}"

    @property
    def unique_suffix(self) -> str:
        return f"{self.component}_{snake(self.spec.prop)}"


def _target(properties: Mapping[str, Any], name: str) -> Any:
    return properties.get(name, properties.get(name.replace(".", "_")))


def _listed_options(factories: Mapping[str, Any], factory: str, prop: str) -> tuple[str, ...]:
    """Options the system itself lists for a property (edge config), if any."""
    definitions = (factories.get(factory) or {}).get("properties") or []
    for definition in definitions if isinstance(definitions, list) else []:
        if not isinstance(definition, dict) or definition.get("id") != prop:
            continue
        raw = (definition.get("schema") or {}).get("options") or []
        values = [o.get("value") if isinstance(o, dict) else o for o in raw]
        return tuple(str(v) for v in values if v is not None)
    return ()


def _value(component: Component, prop: str) -> Any:
    if prop in component.properties:
        return component.properties[prop]
    channel = component.channels.get(property_channel(prop))
    return channel.value if channel else None


def plan_settings(system: System, factories: Mapping[str, Any] | None = None) -> list[Setting]:
    """Settings of the known controllers of a system.

    A property is only offered when the system reports it, as a configured
    property or as its mirror channel.
    """
    settings: list[Setting] = []
    for component in system.of_kind(Kind.CONTROLLER):
        label = f"{component.id} {component.factory}".lower()
        group = next((g for g in GROUPS if g.pattern.search(label)), None)
        if group is None:
            continue
        target = _target(component.properties, group.target)
        if target is None:
            mirror = component.channels.get(property_channel(group.target))
            target = mirror.value if mirror else None
        acts_on = system.components.get(str(target)) if target else None
        own_device = acts_on is not None and acts_on.kind in (Kind.ESS, Kind.EVCS)
        for spec in group.specs:
            mirror_name = property_channel(spec.prop)
            has_mirror = mirror_name in component.channels
            if spec.prop not in component.properties and not has_mirror:
                continue
            initial = _value(component, spec.prop)
            options: tuple[str, ...] = ()
            if spec.platform == "select":
                options = _listed_options(factories or {}, component.factory, spec.prop)
                options = options or spec.options
                if isinstance(initial, str) and initial not in options:
                    options = (*options, initial)
            settings.append(
                Setting(
                    component.id,
                    group.key,
                    spec,
                    str(target) if own_device else None,
                    options,
                    f"{component.id}/{mirror_name}" if has_mirror else None,
                    initial,
                )
            )
    return settings


def translation_keys(platform: str) -> set[str]:
    return {
        f"{group.key}_{snake(spec.prop)}"
        for group in GROUPS
        for spec in group.specs
        if spec.platform == platform
    }


def select_states() -> dict[str, set[str]]:
    """Fallback options per select translation key, as lower-case state keys."""
    return {
        f"{group.key}_{snake(spec.prop)}": {o.lower() for o in spec.options}
        for group in GROUPS
        for spec in group.specs
        if spec.platform == "select"
    }
