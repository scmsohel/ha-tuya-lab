"""Config flow: pick a profile, then enter the device connection details."""
from __future__ import annotations

from typing import Any

import tinytuya
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from . import async_get_profiles
from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_PROFILE,
    CONF_PROTOCOL_VERSION,
    DEFAULT_PROTOCOL_VERSION,
    DOMAIN,
    PROTOCOL_VERSIONS,
)


def test_connection(host: str, device_id: str, local_key: str, version: str) -> str | None:
    """Blocking. Returns an error key or None on success."""
    try:
        dev = tinytuya.Device(device_id, host, local_key, version=float(version))
        dev.set_socketPersistent(False)
        for name, arg in (("set_socketTimeout", 5), ("set_socketRetryLimit", 1)):
            fn = getattr(dev, name, None)
            if fn:
                fn(arg)
        result = dev.status()
    except Exception:  # noqa: BLE001
        return "cannot_connect"
    if not isinstance(result, dict):
        return "cannot_connect"
    if "Error" in result:
        return "invalid_auth" if str(result.get("Err")) == "914" else "cannot_connect"
    return None if result.get("dps") else "cannot_connect"


def _version_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(options=PROTOCOL_VERSIONS, mode=SelectSelectorMode.DROPDOWN)
    )


class TuyaProfileConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._profiles: dict[str, dict[str, Any]] = {}
        self._profile_id: str | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._profiles = await async_get_profiles(self.hass)
        if user_input is not None:
            self._profile_id = user_input[CONF_PROFILE]
            return await self.async_step_device()
        options = [
            SelectOptionDict(value=pid, label=p["name"]) for pid, p in self._profiles.items()
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_PROFILE): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_device(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        profile = self._profiles[self._profile_id]
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
            await self.async_set_unique_id(data[CONF_DEVICE_ID])
            self._abort_if_unique_id_configured()
            error = await self.hass.async_add_executor_job(
                test_connection,
                data[CONF_HOST],
                data[CONF_DEVICE_ID],
                data[CONF_LOCAL_KEY],
                data[CONF_PROTOCOL_VERSION],
            )
            if error is None:
                return self.async_create_entry(
                    title=data[CONF_NAME], data={CONF_PROFILE: self._profile_id, **data}
                )
            errors["base"] = error

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=profile["name"]): str,
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_DEVICE_ID): str,
                vol.Required(CONF_LOCAL_KEY): str,
                vol.Required(
                    CONF_PROTOCOL_VERSION,
                    default=profile.get("default_version", DEFAULT_PROTOCOL_VERSION),
                ): _version_selector(),
            }
        )
        return self.async_show_form(
            step_id="device",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
            error = await self.hass.async_add_executor_job(
                test_connection,
                data[CONF_HOST],
                entry.data[CONF_DEVICE_ID],
                data[CONF_LOCAL_KEY],
                data[CONF_PROTOCOL_VERSION],
            )
            if error is None:
                return self.async_update_reload_and_abort(entry, data_updates=data)
            errors["base"] = error

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_LOCAL_KEY): str,
                vol.Required(CONF_PROTOCOL_VERSION): _version_selector(),
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or dict(entry.data)
            ),
            errors=errors,
        )
