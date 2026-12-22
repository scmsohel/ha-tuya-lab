"""Remote platform: named IR/RF commands (advanced, disabled by default)."""
from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any

from homeassistant.components.remote import RemoteEntity, RemoteEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .blaster import DEFAULT_DEVICE
from .const import CONF_DEVICE_ID, DOMAIN
from .coordinator import TuyaProfileCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TuyaProfileCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        TuyaLabRemote(coordinator, entry, spec)
        for spec in coordinator.profile["entities"]
        if spec.get("platform") == "remote" and coordinator.blaster
    )


class TuyaLabRemote(CoordinatorEntity[TuyaProfileCoordinator], RemoteEntity):
    """Named commands per 'device', via remote.learn_command / send_command."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = (
        RemoteEntityFeature.LEARN_COMMAND | RemoteEntityFeature.DELETE_COMMAND
    )

    def __init__(
        self, coordinator: TuyaProfileCoordinator, entry: ConfigEntry, spec: dict[str, Any]
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.data[CONF_DEVICE_ID]}_{spec['key']}"
        self._attr_device_info = coordinator.device_info
        self._attr_is_on = True
        self._attr_entity_registry_enabled_default = spec.get("enabled_default", True)

    @property
    def available(self) -> bool:
        return self.coordinator.connected

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._attr_is_on = False
        self.async_write_ha_state()

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        ctrl = self.coordinator.blaster
        device = kwargs.get("device")
        repeats = int(kwargs.get("num_repeats") or 1)
        delay = kwargs.get("delay_secs")
        delay = 0.4 if delay is None else float(delay)
        items = [ctrl.resolve(device, c) for c in command]  # validate everything first
        for _ in range(repeats):
            for item in items:
                ctrl.send_item(item)
                await asyncio.sleep(delay)

    async def async_learn_command(self, **kwargs: Any) -> None:
        names = kwargs.get("command") or []
        kind = (kwargs.get("command_type") or "ir").lower()
        if not names:
            raise ServiceValidationError("No command name given")
        if kind not in ("ir", "rf"):
            raise ServiceValidationError("command_type must be 'ir' or 'rf'")
        for name in names:
            await self.coordinator.blaster.async_learn_named(
                kwargs.get("device") or DEFAULT_DEVICE,
                name,
                kind,
                int(kwargs.get("timeout") or 30),
            )

    async def async_delete_command(self, **kwargs: Any) -> None:
        await self.coordinator.blaster.async_delete(
            kwargs.get("device") or DEFAULT_DEVICE, kwargs.get("command") or []
        )
