"""Selects: who leads the storage system, and controller settings with fixed choices."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import FeneconConfigEntry
from .control import Control
from .entity import hub_device, unique_prefix
from .setting_entity import SettingEntity, settings_for
from .settings import Setting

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
    async_add_entities(SettingSelect(entry, s) for s in settings_for(entry, "select"))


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


class SettingSelect(SettingEntity, SelectEntity):
    """A controller property with a fixed set of values."""

    def __init__(self, entry: FeneconConfigEntry, setting: Setting) -> None:
        super().__init__(entry, setting)
        # Home Assistant state keys are lower case; FEMS wants its own spelling.
        self._spelling = {option.lower(): option for option in setting.options}
        self._attr_options = list(self._spelling)

    @property
    def current_option(self) -> str | None:
        option = str(self.raw).lower() if self.raw is not None else None
        return option if option in self._spelling else None

    async def async_select_option(self, option: str) -> None:
        if option != self.current_option:
            await self._write(self._spelling[option])
