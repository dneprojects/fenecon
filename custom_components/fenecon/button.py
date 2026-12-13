"""Button: release the set-point of a storage system."""

from __future__ import annotations

from aiofenecon import Component
from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FeneconConfigEntry
from .control import Control
from .entity import component_device, unique_prefix

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FeneconConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    async_add_entities(
        ReleaseButton(entry, data.control, data.system.components[ess]) for ess in data.control.ess
    )


class ReleaseButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "release_setpoint"

    def __init__(self, entry: FeneconConfigEntry, control: Control, component: Component) -> None:
        self._control = control
        self._component = component.id
        self._attr_unique_id = f"{unique_prefix(entry)}_{component.id}_release_setpoint"
        self._attr_device_info = component_device(entry, component)

    async def async_press(self) -> None:
        await self._control.release(self._component)
