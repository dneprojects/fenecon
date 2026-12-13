"""Sensors: one per planned channel, grouped into a device per component."""

from __future__ import annotations

from typing import Any

from aiofenecon import Component, PowerHold
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import FeneconConfigEntry
from .catalog import Plan, plan
from .const import CONF_DIAGNOSTICS
from .coordinator import ModbusCoordinator, RestCoordinator
from .entity import component_device, hub_device, unique_prefix

PARALLEL_UPDATES = 0

_PRECISION = {"power": 0, "battery": 0, "energy": 1, "voltage": 1, "current": 1}
_SUGGESTED_UNIT = {"energy": "kWh", "voltage": "V", "current": "A"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FeneconConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    fast = data.modbus.addresses if data.modbus else set()
    plans = plan(
        data.system.components.values(),
        diagnostics=entry.options.get(CONF_DIAGNOSTICS, False),
    )
    async_add_entities(
        FeneconSensor(
            entry,
            data.modbus if data.modbus and item.address in fast else data.rest,
            item,
            data.system.components[item.component],
        )
        for item in plans
    )
    async_add_entities(
        SetpointSensor(entry, data.control.hold(ess), data.system.components[ess])
        for ess in data.control.ess
    )


class FeneconSensor(CoordinatorEntity[ModbusCoordinator | RestCoordinator], SensorEntity):
    """A channel of a FEMS component."""

    _attr_has_entity_name = True

    def __init__(
        self,
        entry: FeneconConfigEntry,
        coordinator: ModbusCoordinator | RestCoordinator,
        item: Plan,
        component: Component,
    ) -> None:
        super().__init__(coordinator)
        self._plan = item
        self._attr_unique_id = f"{unique_prefix(entry)}_{item.address}"
        self._attr_device_info = (
            hub_device(entry) if item.on_hub else component_device(entry, component)
        )
        if item.translated:
            self._attr_translation_key = item.translation_key
        else:
            # Generic channels on the hub come from many components: say which.
            self._attr_name = f"{item.component} {item.channel}" if item.on_hub else item.channel
        self._attr_entity_registry_enabled_default = item.enabled
        if item.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if item.device_class:
            self._attr_device_class = SensorDeviceClass(item.device_class)
        if item.state_class:
            self._attr_state_class = SensorStateClass(item.state_class)
        if item.options is not None:
            self._attr_options = list(item.options.values())
        self._attr_native_unit_of_measurement = item.unit
        if item.device_class in _PRECISION:
            self._attr_suggested_display_precision = _PRECISION[item.device_class]
        if item.device_class in _SUGGESTED_UNIT and item.unit != "%":
            self._attr_suggested_unit_of_measurement = _SUGGESTED_UNIT[item.device_class]

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if isinstance(self.coordinator, RestCoordinator):
            self.async_on_remove(self.coordinator.watch(self._plan.address))

    @property
    def native_value(self) -> Any:
        data = self.coordinator.data or {}
        return self._plan.convert(data.get(self._plan.address))


class SetpointSensor(SensorEntity):
    """The set-point this integration currently holds on a storage system."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "setpoint"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = "W"
    _attr_suggested_display_precision = 0

    def __init__(self, entry: FeneconConfigEntry, hold: PowerHold, component: Component) -> None:
        self._hold = hold
        self._attr_unique_id = f"{unique_prefix(entry)}_{component.id}_setpoint"
        self._attr_device_info = component_device(entry, component)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._hold.add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> float | None:
        # No hold is 'unknown': 0 W would be a set-point of its own.
        return self._hold.watts

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        mode = self._hold.mode
        return {"mode": mode.name.lower() if mode else None}
