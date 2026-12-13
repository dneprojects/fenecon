"""Device assignment shared by all platforms."""

from __future__ import annotations

from aiofenecon import Component
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN, MANUFACTURER


def hub_device(entry: ConfigEntry) -> DeviceInfo:
    return DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})


def component_device(entry: ConfigEntry, component: Component) -> DeviceInfo:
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


def unique_prefix(entry: ConfigEntry) -> str:
    return entry.unique_id or entry.entry_id
