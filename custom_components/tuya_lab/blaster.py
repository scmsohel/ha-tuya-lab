"""Shared logic for IR/RF blasters: learn, store, send."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from . import ir_rf
from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import TuyaProfileCoordinator

_LOGGER = logging.getLogger(__name__)

DEFAULT_DEVICE = "default"
# Command prefixes that skip the learned-command store.
RAW_PREFIXES = (("ir:", "ir"), ("key1:", "key1"), ("rf:", "rf"))


class BlasterController:
    """One per config entry. Holds the 'last learned' slots and named commands."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        coordinator: TuyaProfileCoordinator,
        cfg: dict[str, Any],
    ) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self.dp = int(cfg.get("dp", 201))
        self.learn_dp = int(cfg.get("learn_dp", 202))
        self.rf_freq = str(cfg.get("rf_frequency", "433"))
        self.learn_timeout = int(cfg.get("learn_timeout", 30))
        self.learning = False
        self.last: dict[str, str] = {}
        self.devices: dict[str, dict[str, dict[str, str]]] = {}
        self._notif = f"{DOMAIN}_learn_{entry_id}"
        self._store: Store = Store(hass, 1, f"{DOMAIN}.{entry_id}.commands")

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.last = data.get("last", {})
        self.devices = data.get("devices", {})

    async def _async_save(self) -> None:
        await self._store.async_save({"last": self.last, "devices": self.devices})

    async def _notify(self, message: str) -> None:
        await self.hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "notification_id": self._notif,
                "title": "Tuya Lab: IR/RF blaster",
                "message": message,
            },
        )

    async def _dismiss(self) -> None:
        await self.hass.services.async_call(
            "persistent_notification", "dismiss", {"notification_id": self._notif}
        )

    # ---- learning -------------------------------------------------------
    async def async_learn(self, kind: str, what: str, timeout: int) -> str:
        """Put the blaster in learn mode and return the captured code."""
        if self.learning:
            raise HomeAssistantError("Already learning, wait for it to finish")
        self.learning = True
        try:
            self.coordinator.send(self.dp, ir_rf.study_start(kind, self.rf_freq))
            await self._notify(
                f"Learning {kind.upper()}: point your remote at the blaster and press "
                f"{what} now ({timeout} s)."
            )
            try:
                value = await self.coordinator.async_wait_for_dp(self.learn_dp, timeout)
            except TimeoutError:
                raise HomeAssistantError(
                    f"Timed out: no {kind.upper()} signal received in {timeout} s"
                ) from None
            finally:
                try:
                    self.coordinator.send(self.dp, ir_rf.study_stop(kind, self.rf_freq))
                except HomeAssistantError:
                    pass
        finally:
            self.learning = False
        if not isinstance(value, str) or not value:
            raise HomeAssistantError(f"Unexpected learn result: {value!r}")
        _LOGGER.debug("Learned %s code (%d chars)", kind, len(value))
        return value

    def start_learn_last(self, kind: str) -> None:
        """Button press: learn in the background, store in the 'last' slot."""
        if not self.coordinator.connected:
            raise HomeAssistantError("Device is not connected")
        if self.learning:
            raise HomeAssistantError("Already learning, wait for it to finish")
        self.hass.async_create_background_task(
            self._learn_last(kind), f"{DOMAIN} learn {kind}"
        )

    async def _learn_last(self, kind: str) -> None:
        try:
            code = await self.async_learn(kind, "a button", self.learn_timeout)
        except HomeAssistantError as err:
            await self._notify(f"Learn failed: {err}")
            return
        self.last[kind] = code
        await self._async_save()
        await self._notify(
            f"Captured {kind.upper()} signal. Press **Send {kind.upper()}** to replay it."
        )

    def send_last(self, kind: str) -> None:
        code = self.last.get(kind)
        if code is None:
            raise ServiceValidationError(
                f"Nothing learned yet. Press 'Learn {kind.upper()}' first"
            )
        self.coordinator.send(self.dp, ir_rf.build_send(kind, code))

    # ---- named commands (remote entity) ---------------------------------
    def resolve(self, device: str | None, name: str) -> dict[str, str]:
        for prefix, kind in RAW_PREFIXES:
            if name.startswith(prefix):
                return {"type": kind, "code": name[len(prefix) :]}
        device = device or DEFAULT_DEVICE
        entry = self.devices.get(device, {}).get(name)
        if entry is None:
            raise ServiceValidationError(
                f"Command '{name}' is not learned for device '{device}'"
            )
        return entry

    def send_item(self, item: dict[str, str]) -> None:
        self.coordinator.send(self.dp, ir_rf.build_send(item["type"], item["code"]))

    async def async_learn_named(
        self, device: str, name: str, kind: str, timeout: int
    ) -> None:
        code = await self.async_learn(kind, f"**{name}**", timeout)
        self.devices.setdefault(device, {})[name] = {"type": kind, "code": code}
        await self._async_save()
        await self._dismiss()

    async def async_delete(self, device: str, names: list[str]) -> None:
        commands = self.devices.get(device, {})
        for name in names:
            commands.pop(name, None)
        if device in self.devices and not commands:
            del self.devices[device]
        await self._async_save()
