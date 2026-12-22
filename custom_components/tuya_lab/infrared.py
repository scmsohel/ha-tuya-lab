"""Native Home Assistant infrared emitter, so HAIR and IR consumer integrations work."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components.infrared import InfraredCommand, InfraredEmitterEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ir_rf
from .const import CONF_DEVICE_ID, DOMAIN
from .coordinator import TuyaProfileCoordinator

_LOGGER = logging.getLogger(__name__)

MAX_PAYLOAD = 3072  # DP 201 (ir_send) maxlen
REPEAT_GAP = 0.4  # seconds between repeated sends


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TuyaProfileCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        TuyaLabIrEmitter(coordinator, entry.data[CONF_DEVICE_ID], spec)
        for spec in coordinator.profile["entities"]
        if spec.get("platform") == "infrared"
    )


def _signed_timings(command: InfraredCommand) -> list[int]:
    raw = command.get_raw_timings()
    if not all(isinstance(t, int) for t in raw):
        raise HomeAssistantError(
            "Unsupported infrared-protocols version, update Home Assistant to 2026.5 or newer"
        )
    return list(raw)


class TuyaLabIrEmitter(CoordinatorEntity[TuyaProfileCoordinator], InfraredEmitterEntity):
    """IR emitter backed by the blaster's DP 201 (send_ir)."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TuyaProfileCoordinator, device_id: str, spec: dict[str, Any]
    ) -> None:
        super().__init__(coordinator)
        self._dp = int(spec["dp"])
        self._attr_unique_id = f"{device_id}_{spec['key']}"
        self._attr_name = spec["name"]
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return self.coordinator.connected

    async def async_send_command(self, command: InfraredCommand) -> None:
        try:
            code = ir_rf.timings_to_code(_signed_timings(command))
        except ValueError as err:
            raise HomeAssistantError(f"Cannot send empty IR command: {err}") from err
        payload = ir_rf.ir_send(code)
        if len(payload) > MAX_PAYLOAD:
            raise HomeAssistantError(
                "IR command is too long for this blaster "
                f"({len(payload)} > {MAX_PAYLOAD} characters)"
            )
        modulation = getattr(command, "modulation", None)
        if modulation:
            _LOGGER.debug("Command modulation %s Hz (blaster uses its own carrier)", modulation)
        repeats = 1 + int(getattr(command, "repeat_count", 0) or 0)
        for i in range(repeats):
            self.coordinator.send(self._dp, payload)
            if i < repeats - 1:
                await asyncio.sleep(REPEAT_GAP)
