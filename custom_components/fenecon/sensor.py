"""Sensors: one per planned channel, grouped into a device per component."""

from __future__ import annotations

from typing import Any

from aiofenecon import Component
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import FeneconConfigEntry
from .catalog import Plan, plan
from .const import CONF_DIAGNOSTICS, DOMAIN, MANUFACTURER
from .coordinator import ModbusCoordinator, RestCoordinator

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


def _device(entry: FeneconConfigEntry, component: Component, on_hub: bool) -> DeviceInfo:
    if on_hub:
        return DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
    info = DeviceInfo(
        identifiers={(DOMAIN, f"{entry.entry_id}_{component.id}")},
        manufacturer=MANUFACTURER,
        model=component.factory or None,
        via_device=(DOMAIN, entry.entry_id),
    )
    if component.alias and component.alias != component.id:
        info["name"] = component.alias
    else:
        info["translation_key"] = component.kind.value
        info["translation_placeholders"] = {"id": component.id}
    return info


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
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_{item.address}"
        self._attr_device_info = _device(entry, component, item.on_hub)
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
