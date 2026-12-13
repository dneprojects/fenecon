"""Numbers: the storage set-point and numeric controller settings."""

from __future__ import annotations

from typing import Any

from aiofenecon import Component, EssMode
from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FeneconConfigEntry
from .control import Control
from .entity import component_device, unique_prefix
from .setting_entity import SettingEntity, settings_for
from .settings import Setting

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FeneconConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    async_add_entities(
        SetpointNumber(entry, data.control, data.system.components[ess]) for ess in data.control.ess
    )
    async_add_entities(SettingNumber(entry, s) for s in settings_for(entry, "number"))


class SetpointNumber(NumberEntity):
    """The power set-point held on a storage system; writing it sets 'exactly'.

    Positive discharges, negative charges. Without a set-point the state is
    unknown: 0 W would be a set-point of its own.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "setpoint"
    _attr_device_class = NumberDeviceClass.POWER
    _attr_native_unit_of_measurement = "W"
    _attr_native_min_value = -100000
    _attr_native_max_value = 100000
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: FeneconConfigEntry, control: Control, component: Component) -> None:
        self._control = control
        self._component = component.id
        self._hold = control.hold(component.id)
        self._attr_unique_id = f"{unique_prefix(entry)}_{component.id}_setpoint"
        self._attr_device_info = component_device(entry, component)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._hold.add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> float | None:
        return self._hold.watts

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        mode = self._hold.mode
        return {"mode": mode.name.lower() if mode else None}

    async def async_set_native_value(self, value: float) -> None:
        await self._control.set_power(self._component, EssMode.EQUALS, value, None)


class SettingNumber(SettingEntity, NumberEntity):
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: FeneconConfigEntry, setting: Setting) -> None:
        super().__init__(entry, setting)
        self._attr_native_min_value = setting.spec.minimum
        self._attr_native_max_value = setting.spec.maximum
        self._attr_native_step = setting.spec.step
        self._attr_native_unit_of_measurement = setting.spec.unit

    @property
    def native_value(self) -> float | None:
        raw = self.raw
        if isinstance(raw, bool) or raw is None:
            return None
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        await self._write(int(value) if value == int(value) else value)
