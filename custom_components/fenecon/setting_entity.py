"""Base of the entities that show and change a controller setting."""

from __future__ import annotations

from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import FeneconConfigEntry
from .coordinator import RestCoordinator
from .entity import component_device, hub_device, unique_prefix
from .settings import Setting


def settings_for(entry: FeneconConfigEntry, platform: str) -> list[Setting]:
    return [s for s in entry.runtime_data.settings if s.spec.platform == platform]


class SettingEntity(CoordinatorEntity[RestCoordinator]):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: FeneconConfigEntry, setting: Setting) -> None:
        data = entry.runtime_data
        super().__init__(data.rest)
        self._control = data.control
        self._setting = setting
        # Used until the mirror channel has been read, and when there is none.
        self._fallback = setting.initial
        self._attr_translation_key = setting.translation_key
        self._attr_unique_id = f"{unique_prefix(entry)}_{setting.unique_suffix}"
        target = data.system.components.get(setting.device or "")
        self._attr_device_info = component_device(entry, target) if target else hub_device(entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._setting.address:
            self.async_on_remove(self.coordinator.watch(self._setting.address))

    @property
    def available(self) -> bool:
        # A setting stays operable from its last known value during a poll failure.
        return True

    @property
    def raw(self) -> Any:
        value = (self.coordinator.data or {}).get(self._setting.address or "")
        return self._fallback if value is None else value

    async def _write(self, value: Any) -> None:
        if value == self.raw:
            return  # every write wears the system's flash storage
        await self._control.set_setting(self._setting, value)
        self._fallback = value
        if self._setting.address:
            # Show the new value now instead of the old one until the next poll.
            self.coordinator.async_set_updated_data(
                {**(self.coordinator.data or {}), self._setting.address: value}
            )
        self.async_write_ha_state()
