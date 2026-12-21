"""Push coordinator fed by the background worker thread."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    DOMAIN,
)
from .tuya_device import TuyaLocalWorker

_LOGGER = logging.getLogger(__name__)


class TuyaProfileCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Holds the latest DP values (keyed by DP id as string)."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, profile: dict[str, Any]
    ) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN} {entry.title}", update_interval=None)
        self.profile = profile
        self.connected = False
        self.data = {}
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.data[CONF_DEVICE_ID])},
            name=entry.title,
            manufacturer="Tuya",
            model=profile["name"],
        )
        self._worker = TuyaLocalWorker(
            host=entry.data[CONF_HOST],
            device_id=entry.data[CONF_DEVICE_ID],
            local_key=entry.data[CONF_LOCAL_KEY],
            version=float(entry.data[CONF_PROTOCOL_VERSION]),
            trigger=profile.get("trigger"),
            stale_timeout=int(profile.get("stale_timeout", 90)),
            poll_interval=int(profile.get("poll_interval", 300)),
            on_dps=lambda dps: hass.loop.call_soon_threadsafe(self._handle_dps, dps),
            on_state=lambda ok: hass.loop.call_soon_threadsafe(self._handle_state, ok),
        )

    def start(self) -> None:
        self._worker.start()

    async def async_shutdown(self) -> None:
        await super().async_shutdown()
        self._worker.stop()
        if self._worker.is_alive():
            await self.hass.async_add_executor_job(self._worker.join, 8)

    @callback
    def _handle_state(self, connected: bool) -> None:
        if connected != self.connected:
            self.connected = connected
            self.async_update_listeners()

    @callback
    def _handle_dps(self, dps: dict[str, Any]) -> None:
        merged = {**(self.data or {}), **{str(k): v for k, v in dps.items()}}
        self.async_set_updated_data(merged)
