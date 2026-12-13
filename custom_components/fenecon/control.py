"""Set-points for the storage systems and who leads them.

FEMS keeps optimising on its own. Set-points are therefore only accepted while
the user has chosen external control; switching back releases them.
"""

from __future__ import annotations

from typing import Any

from aiofenecon import (
    Component,
    EssMode,
    Fenecon,
    FeneconAccessError,
    FeneconError,
    Kind,
    PowerHold,
    System,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN

# FEMS controllers that move the storage by their own plan.
_COMPETING = ("timeofusetariff", "time-of-use-tariff", "gridoptimizedcharge")


def competing_controllers(system: System) -> list[str]:
    """Ids of active FEMS controllers that may contradict an external set-point."""
    found: list[str] = []
    for component in system.of_kind(Kind.CONTROLLER):
        label = f"{component.id} {component.factory}".lower()
        if any(name in label for name in _COMPETING) and _mode(component) != "OFF":
            found.append(component.id)
    return found


def _mode(component: Component) -> Any:
    if "mode" in component.properties:
        return component.properties["mode"]
    channel = component.channels.get("_PropertyMode")
    return channel.value if channel else None


class Control:
    """Set-point holds of one FEMS."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: Fenecon, system: System
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._client = client
        self._system = system
        writable = client.modbus_addresses
        self.ess: list[str] = [
            c.id
            for c in system.of_kind(Kind.ESS)
            if system.write_access or f"{c.id}/{EssMode.EQUALS.value}" in writable
        ]
        self.external = False
        self._holds: dict[str, PowerHold] = {}

    @property
    def available(self) -> bool:
        return bool(self.ess)

    def hold(self, component: str) -> PowerHold:
        if component not in self._holds:
            self._holds[component] = self._client.power_hold(component)
        return self._holds[component]

    async def set_power(
        self, component: str, mode: EssMode, watts: float, duration: float | None
    ) -> None:
        if not self.external:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="fems_leads")
        try:
            await self.hold(component).start(mode, watts, duration)
        except FeneconAccessError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="no_write_access"
            ) from err
        except FeneconError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def release(self, component: str | None = None) -> None:
        """Release one hold or all of them."""
        for name, hold in self._holds.items():
            if component in (None, name):
                await hold.release()

    async def set_external(self, external: bool) -> None:
        self.external = external
        issue_id = f"competing_{self._entry.entry_id}"
        competing = competing_controllers(self._system) if external else []
        if competing:
            ir.async_create_issue(
                self._hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="competing_controllers",
                translation_placeholders={"controllers": ", ".join(competing)},
            )
        else:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        if not external:
            await self.release()
