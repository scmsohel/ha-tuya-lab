"""Binary sensor platform: local connection status."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DEVICE_ID, DOMAIN
from .coordinator import TuyaProfileCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TuyaProfileCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        TuyaLabOnline(coordinator, entry.data[CONF_DEVICE_ID], spec)
        for spec in coordinator.profile["entities"]
        if spec.get("platform") == "binary_sensor"
    )


class TuyaLabOnline(CoordinatorEntity[TuyaProfileCoordinator], BinarySensorEntity):
    """On while Home Assistant holds a working local connection to the device."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(
        self, coordinator: TuyaProfileCoordinator, device_id: str, spec: dict[str, Any]
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{device_id}_{spec['key']}"
        self._attr_name = spec["name"]
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return True  # offline is a valid state, not "unavailable"

    @property
    def is_on(self) -> bool:
        return self.coordinator.connected
