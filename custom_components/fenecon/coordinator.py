"""Polling: a fast Modbus coordinator and a slow REST coordinator."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from aiofenecon import Fenecon, FeneconError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class ModbusCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Reads every decoded Modbus register in one go."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: Fenecon, seconds: int
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} modbus",
            update_interval=timedelta(seconds=seconds),
        )
        self.client = client
        self.addresses = client.modbus_addresses

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return dict(await self.client.read_modbus())
        except FeneconError as err:
            raise UpdateFailed(str(err)) from err


class RestCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Reads over REST exactly the channels enabled entities watch."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: Fenecon, seconds: int
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} rest",
            update_interval=timedelta(seconds=seconds),
        )
        self.client = client
        self._watched: dict[str, int] = {}
        self._kick: CALLBACK_TYPE | None = None

    @callback
    def watch(self, address: str) -> Callable[[], None]:
        """Include an address in the polls; the returned callable ends that."""
        self._watched[address] = self._watched.get(address, 0) + 1
        # Entities arrive in a burst: fetch once shortly after the last one.
        if self._kick is not None:
            self._kick()
        self._kick = async_call_later(self.hass, 0.5, self._fetch_now)

        @callback
        def unwatch() -> None:
            count = self._watched.get(address, 0) - 1
            if count > 0:
                self._watched[address] = count
            else:
                self._watched.pop(address, None)

        return unwatch

    async def _fetch_now(self, _now: Any) -> None:
        self._kick = None
        await self.async_refresh()

    async def async_shutdown(self) -> None:
        if self._kick is not None:
            self._kick()
            self._kick = None
        await super().async_shutdown()

    async def _async_update_data(self) -> dict[str, Any]:
        if not self._watched:
            return {}
        try:
            channels = await self.client.read_rest(list(self._watched))
        except FeneconError as err:
            raise UpdateFailed(str(err)) from err
        return {address: channel.value for address, channel in channels.items()}
