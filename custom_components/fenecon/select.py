"""Who leads the storage system: FEMS itself or set-points from outside."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import FeneconConfigEntry
from .control import Control
from .entity import hub_device, unique_prefix

PARALLEL_UPDATES = 0

FEMS = "fems"
EXTERNAL = "external"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FeneconConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    control = entry.runtime_data.control
    if control.available:
        async_add_entities([ControlModeSelect(entry, control)])


class ControlModeSelect(SelectEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "control_mode"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = [FEMS, EXTERNAL]  # noqa: RUF012
    _attr_current_option = FEMS

    def __init__(self, entry: FeneconConfigEntry, control: Control) -> None:
        self._control = control
        self._attr_unique_id = f"{unique_prefix(entry)}_control_mode"
        self._attr_device_info = hub_device(entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state == EXTERNAL:
            self._attr_current_option = EXTERNAL
            await self._control.set_external(True)

    async def async_select_option(self, option: str) -> None:
        await self._control.set_external(option == EXTERNAL)
        self._attr_current_option = option
        self.async_write_ha_state()
