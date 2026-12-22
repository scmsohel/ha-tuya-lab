"""Button platform: Learn / Send buttons for IR/RF blasters."""
from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DEVICE_ID, DOMAIN
from .coordinator import TuyaProfileCoordinator

ACTIONS = {"learn_ir", "learn_rf", "send_ir", "send_rf"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TuyaProfileCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        TuyaLabButton(coordinator, entry.data[CONF_DEVICE_ID], spec)
        for spec in coordinator.profile["entities"]
        if spec.get("platform") == "button"
        and spec.get("action") in ACTIONS
        and coordinator.blaster
    )


class TuyaLabButton(CoordinatorEntity[TuyaProfileCoordinator], ButtonEntity):
    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TuyaProfileCoordinator, device_id: str, spec: dict[str, Any]
    ) -> None:
        super().__init__(coordinator)
        self._action = spec["action"]
        self._attr_unique_id = f"{device_id}_{spec['key']}"
        self._attr_name = spec["name"]
        self._attr_icon = spec.get("icon")
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return self.coordinator.connected

    async def async_press(self) -> None:
        verb, kind = self._action.split("_")  # "learn"/"send", "ir"/"rf"
        ctrl = self.coordinator.blaster
        if verb == "learn":
            ctrl.start_learn_last(kind)
        else:
            ctrl.send_last(kind)
