"""On/off controller settings."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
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
    async_add_entities(SettingSwitch(entry, s) for s in settings_for(entry, "switch"))


def as_bool(raw: Any) -> bool | None:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int):
        return raw != 0
    if isinstance(raw, str) and raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    return None


class SettingSwitch(SettingEntity, SwitchEntity):
    @property
    def is_on(self) -> bool | None:
        return as_bool(self.raw)

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self.is_on is not True:
            await self._write(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.is_on is not False:
            await self._write(False)
