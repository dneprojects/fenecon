"""Time-of-day controller settings (stored by FEMS as "HH:MM")."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FeneconConfigEntry
from .setting_entity import SettingEntity, settings_for

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FeneconConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(SettingTime(entry, s) for s in settings_for(entry, "time"))


class SettingTime(SettingEntity, TimeEntity):
    @property
    def native_value(self) -> time | None:
        try:
            hour, minute = str(self.raw).split(":")[:2]
            return time(int(hour), int(minute))
        except (TypeError, ValueError):
            return None

    async def async_set_value(self, value: time) -> None:
        await self._write(f"{value.hour:02d}:{value.minute:02d}")
