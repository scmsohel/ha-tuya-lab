"""Background thread that talks to a Tuya device over the LAN (tinytuya)."""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

import tinytuya

_LOGGER = logging.getLogger(__name__)

RECONNECT_DELAY = 10


class TuyaLocalWorker(threading.Thread):
    """Keeps one persistent local connection, triggers pushes, reports DPs."""

    def __init__(
        self,
        *,
        host: str,
        device_id: str,
        local_key: str,
        version: float,
        trigger: dict[str, Any] | None,
        stale_timeout: int,
        poll_interval: int,
        on_dps: Callable[[dict[str, Any]], None],
        on_state: Callable[[bool], None],
    ) -> None:
        super().__init__(daemon=True, name=f"tuya_lab_{device_id}")
        self._host = host
        self._device_id = device_id
        self._local_key = local_key
        self._version = version
        self._trigger = trigger
        self._stale_timeout = stale_timeout
        self._poll_interval = poll_interval
        self._on_dps = on_dps
        self._on_state = on_state
        self._stop_event = threading.Event()
        self._was_connected = False

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._session()
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("%s: session ended: %s", self._host, err)
            if self._was_connected:
                _LOGGER.warning("%s: lost connection, retrying", self._host)
                self._was_connected = False
            self._on_state(False)
            self._stop_event.wait(RECONNECT_DELAY)

    def _new_device(self) -> tinytuya.Device:
        dev = tinytuya.Device(
            self._device_id, self._host, self._local_key, version=self._version
        )
        dev.set_socketPersistent(True)
        for name, arg in (("set_socketTimeout", 3), ("set_socketRetryLimit", 1)):
            fn = getattr(dev, name, None)
            if fn:
                fn(arg)
        return dev

    def _emit(self, result: Any) -> None:
        if not isinstance(result, dict):
            return
        if "Error" in result:
            raise ConnectionError(result.get("Error"))
        dps = result.get("dps")
        if not dps and isinstance(result.get("data"), dict):
            dps = result["data"].get("dps")
        if dps:
            _LOGGER.debug("%s: dps %s", self._host, dps)
            self._on_dps(dict(dps))
            self._last_data = time.monotonic()

    def _session(self) -> None:
        dev = self._new_device()
        self._last_data = time.monotonic()
        first = dev.status()
        if not isinstance(first, dict) or "Error" in first:
            raise ConnectionError(first)
        self._on_state(True)
        if not self._was_connected:
            _LOGGER.info("%s: connected", self._host)
        self._was_connected = True
        self._emit(first)

        last_trigger = 0.0
        last_poll = time.monotonic()
        try:
            while not self._stop_event.is_set():
                now = time.monotonic()
                if self._trigger and now - last_trigger >= self._trigger["interval"]:
                    dev.set_value(self._trigger["dp"], self._trigger["value"], nowait=True)
                    last_trigger = now
                if self._poll_interval and now - last_poll >= self._poll_interval:
                    self._emit(dev.status())
                    last_poll = now
                self._emit(dev.receive())
                if time.monotonic() - self._last_data > self._stale_timeout:
                    raise TimeoutError("no data from device")
        finally:
            try:
                dev.close()
            except Exception:  # noqa: BLE001
                pass
