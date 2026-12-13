"""Numeric controller settings."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FeneconConfigEntry
from .setting_entity import SettingEntity, settings_for
from .settings import Setting

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FeneconConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(SettingNumber(entry, s) for s in settings_for(entry, "number"))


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
