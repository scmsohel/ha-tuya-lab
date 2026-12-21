"""Tuya Lab: local Tuya devices described by JSON profiles."""
from __future__ import annotations

from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .const import CONF_PROFILE, DOMAIN
from .coordinator import TuyaProfileCoordinator
from .profile import load_profiles

PLATFORMS = [Platform.SENSOR]


async def async_get_profiles(hass: HomeAssistant) -> dict[str, dict]:
    """Built-in profiles + user profiles in <config>/tuya_lab/profiles."""
    extra = Path(hass.config.path(DOMAIN, "profiles"))
    return await hass.async_add_executor_job(load_profiles, extra)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    profiles = await async_get_profiles(hass)
    profile = profiles.get(entry.data[CONF_PROFILE])
    if profile is None:
        raise ConfigEntryError(f"Profile '{entry.data[CONF_PROFILE]}' not found")

    coordinator = TuyaProfileCoordinator(hass, entry, profile)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        coordinator: TuyaProfileCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_shutdown()
    return unload_ok
