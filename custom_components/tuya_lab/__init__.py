"""Tuya Lab: local Tuya devices described by JSON profiles."""
from __future__ import annotations

from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers import entity_registry as er

from .const import CONF_DEVICE_ID, CONF_PROFILE, DOMAIN
from .blaster import BlasterController
from .coordinator import TuyaProfileCoordinator
from .profile import find_profile, load_profiles

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.REMOTE,
]
if hasattr(Platform, "INFRARED"):  # Home Assistant 2026.4+
    PLATFORMS.append(Platform.INFRARED)


async def async_get_profiles(hass: HomeAssistant) -> dict[str, dict]:
    """Built-in profiles + user profiles in <config>/tuya_lab/profiles."""
    extra = Path(hass.config.path(DOMAIN, "profiles"))
    return await hass.async_add_executor_job(load_profiles, extra)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    profiles = await async_get_profiles(hass)
    profile = find_profile(profiles, entry.data[CONF_PROFILE])
    if profile is None:
        raise ConfigEntryError(f"Profile '{entry.data[CONF_PROFILE]}' not found")

    _remove_stale_entities(hass, entry, profile)
    coordinator = TuyaProfileCoordinator(hass, entry, profile)
    if profile.get("blaster"):
        coordinator.blaster = BlasterController(
            hass, entry.entry_id, coordinator, profile["blaster"]
        )
        await coordinator.blaster.async_load()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    coordinator.start()
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload when options (update interval) change."""
    await hass.config_entries.async_reload(entry.entry_id)


def _remove_stale_entities(hass: HomeAssistant, entry: ConfigEntry, profile: dict) -> None:
    """Drop registry entries for entities the profile no longer provides."""
    valid = {f"{entry.data[CONF_DEVICE_ID]}_{e['key']}" for e in profile["entities"]}
    registry = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(registry, entry.entry_id):
        if ent.unique_id not in valid:
            registry.async_remove(ent.entity_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        coordinator: TuyaProfileCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_shutdown()
    return unload_ok
