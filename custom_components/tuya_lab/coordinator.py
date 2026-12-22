"""Push coordinator fed by the background worker thread."""
from __future__ import annotations

import asyncio
import logging
import time
from functools import partial
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)
from .discovery import scan_devices
from .tuya_device import TuyaLocalWorker

_LOGGER = logging.getLogger(__name__)

# Samples arriving up to this many seconds early still count as "due".
_JITTER = 5


class TuyaProfileCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Holds the latest DP values (keyed by DP id as string)."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, profile: dict[str, Any]
    ) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN} {entry.title}", update_interval=None)
        self.profile = profile
        self._entry = entry
        self._rediscovering = False
        self._last_discovery = 0.0
        self.connected = False
        self.data = {}
        self._latest: dict[str, Any] = {}
        self._last_publish = 0.0
        self._interval = int(entry.options.get(CONF_UPDATE_INTERVAL, 0))
        self._live_dps = {str(d) for d in profile.get("live_dps", [])}
        self._waiters: dict[str, list[asyncio.Future]] = {}
        self.blaster = None  # BlasterController, set up by __init__ for blaster profiles
        has_remote = any(e.get("platform") == "remote" for e in profile["entities"])

        trigger = profile.get("trigger")
        stale = int(profile.get("stale_timeout", 90))
        if trigger:
            trigger = dict(trigger)
            # No need to poke the device more often than we publish.
            trigger["interval"] = max(int(trigger["interval"]), self._interval)
        if self._interval and stale:
            stale = max(stale, self._interval + 90)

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
            trigger=trigger,
            stale_timeout=stale,
            poll_interval=int(profile.get("poll_interval", 300)),
            on_dps=lambda dps: hass.loop.call_soon_threadsafe(self._handle_dps, dps),
            on_state=lambda ok: hass.loop.call_soon_threadsafe(self._handle_state, ok),
            socket_timeout=1 if has_remote else 3,
            heartbeat_interval=int(profile.get("heartbeat_interval", 0)),
            on_failure=lambda n: hass.loop.call_soon_threadsafe(self._handle_failure, n),
        )

    def start(self) -> None:
        self._worker.start()

    async def async_shutdown(self) -> None:
        await super().async_shutdown()
        self._worker.stop()
        if self._worker.is_alive():
            await self.hass.async_add_executor_job(self._worker.join, 8)

    def send(self, dp: int, value: Any) -> None:
        """Write a DP value to the device (via the worker thread)."""
        if not self.connected:
            raise HomeAssistantError("Device is not connected")
        self._worker.send(dp, value)

    async def async_wait_for_dp(self, dp: int, timeout: float) -> Any:
        """Wait until the device next reports this DP."""
        fut = self.hass.loop.create_future()
        self._waiters.setdefault(str(dp), []).append(fut)
        try:
            return await asyncio.wait_for(fut, timeout)
        finally:
            waiters = self._waiters.get(str(dp), [])
            if fut in waiters:
                waiters.remove(fut)

    @callback
    def _handle_failure(self, failures: int) -> None:
        """Couldn't connect: every 3rd failure, look for the device at a new IP."""
        if failures < 3 or failures % 3:
            return
        if self._rediscovering or time.monotonic() - self._last_discovery < 300:
            return
        self._rediscovering = True
        self.hass.async_create_background_task(
            self._async_rediscover(), f"{DOMAIN} rediscover"
        )

    async def _async_rediscover(self) -> None:
        device_id = self._entry.data[CONF_DEVICE_ID]
        try:
            found = await self.hass.async_add_executor_job(
                partial(scan_devices, 12, [device_id])
            )
        finally:
            self._last_discovery = time.monotonic()
            self._rediscovering = False
        info = found.get(device_id)
        if info and info["ip"] != self._entry.data[CONF_HOST]:
            _LOGGER.warning(
                "%s moved from %s to %s, updating",
                self._entry.title,
                self._entry.data[CONF_HOST],
                info["ip"],
            )
            # The update listener reloads the entry with the new address.
            self.hass.config_entries.async_update_entry(
                self._entry, data={**self._entry.data, CONF_HOST: info["ip"]}
            )

    @callback
    def _handle_state(self, connected: bool) -> None:
        if connected != self.connected:
            self.connected = connected
            self.async_update_listeners()

    @callback
    def _handle_dps(self, dps: dict[str, Any]) -> None:
        incoming = {str(k): v for k, v in dps.items()}
        for dp, value in incoming.items():
            for fut in self._waiters.pop(dp, []):
                if not fut.done():
                    fut.set_result(value)
        self._latest.update(incoming)
        is_live = bool(self._live_dps) and bool(set(incoming) & self._live_dps)
        only_live = bool(self._live_dps) and set(incoming) <= self._live_dps
        now = time.monotonic()
        if (
            self._interval
            and only_live
            and now - self._last_publish < self._interval - _JITTER
        ):
            return  # too soon, keep the value for the next publish
        if is_live:
            self._last_publish = now
        self.async_set_updated_data(dict(self._latest))
