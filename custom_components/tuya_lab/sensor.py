"""Sensor platform, built from the profile's entity list."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DEVICE_ID, DOMAIN
from .coordinator import TuyaProfileCoordinator
from .profile import decode_value


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TuyaProfileCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        TuyaProfileSensor(coordinator, entry.data[CONF_DEVICE_ID], spec)
        for spec in coordinator.profile["entities"]
        if spec.get("platform", "sensor") == "sensor"
    )


class TuyaProfileSensor(CoordinatorEntity[TuyaProfileCoordinator], SensorEntity):
    """One sensor described by a profile entity spec."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TuyaProfileCoordinator, device_id: str, spec: dict[str, Any]
    ) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._dp = str(spec["dp"])
        self._attr_unique_id = f"{device_id}_{spec['key']}"
        self._attr_name = spec["name"]
        self._attr_native_unit_of_measurement = spec.get("unit")
        if dc := spec.get("device_class"):
            self._attr_device_class = SensorDeviceClass(dc)
        if sc := spec.get("state_class"):
            self._attr_state_class = SensorStateClass(sc)
        if (prec := spec.get("precision")) is not None:
            self._attr_suggested_display_precision = prec
        if cat := spec.get("entity_category"):
            self._attr_entity_category = EntityCategory(cat)
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return self.coordinator.connected and self._dp in (self.coordinator.data or {})

    @property
    def native_value(self) -> Any:
        return decode_value((self.coordinator.data or {}).get(self._dp), self._spec)
