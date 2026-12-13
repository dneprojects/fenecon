"""Diagnostics download: what discovery found, for supporting unknown systems."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import FeneconConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FeneconConfigEntry
) -> dict[str, Any]:
    data = entry.runtime_data
    system = data.system
    table = system.modbus
    return {
        "version": system.version,
        "write_access": system.write_access,
        "options": dict(entry.options),
        "components": {
            component.id: {
                "kind": component.kind.value,
                "factory": component.factory,
                "channels": {
                    name: f"{channel.type} {channel.access_mode} {channel.unit}".strip()
                    for name, channel in sorted(component.channels.items())
                },
            }
            for component in system.components.values()
        },
        # Unnamed natures are the ones the library cannot decode yet.
        "modbus": None
        if table is None
        else [
            {
                "component": block.id,
                "address": block.address,
                "natures": [
                    {
                        "name": nature.name,
                        "hash": f"0x{nature.hash:04x}",
                        "address": nature.address,
                        "length": nature.length,
                    }
                    for nature in block.natures
                ],
            }
            for block in table.components
        ],
        "modbus_polling": data.modbus is not None,
    }
