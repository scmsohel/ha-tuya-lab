"""Config flow: pick a profile, then enter the device connection details."""
from __future__ import annotations

from typing import Any

import tinytuya
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from . import async_get_profiles
from .discovery import match_profile, scan_devices
from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_PROFILE,
    CONF_PROTOCOL_VERSION,
    CONF_UPDATE_INTERVAL,
    DEFAULT_PROTOCOL_VERSION,
    DOMAIN,
    PROTOCOL_VERSIONS,
    UPDATE_INTERVAL_OPTIONS,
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
    return None if "dps" in result else "cannot_connect"


def _version_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(options=PROTOCOL_VERSIONS, mode=SelectSelectorMode.DROPDOWN)
    )


class TuyaProfileConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TuyaLabOptionsFlow()

    def __init__(self) -> None:
        self._device: dict[str, Any] = {}
        self._found: dict[str, dict[str, Any]] = {}
        self._picked: dict[str, Any] = {}
        self._picked_profile: dict[str, Any] | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """First step: scan the LAN or type the details in."""
        return self.async_show_menu(step_id="user", menu_options=["scan", "manual"])

    # ---- scan path ------------------------------------------------------
    async def async_step_scan(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        found = await self.hass.async_add_executor_job(scan_devices)
        configured = {e.unique_id for e in self._async_current_entries()}
        self._found = {d: i for d, i in found.items() if d not in configured}
        if not self._found:
            return self._manual_form({"base": "no_devices_found"})
        return await self.async_step_pick()

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        profiles = await async_get_profiles(self.hass)
        if user_input is not None:
            device_id = user_input["device"]
            await self.async_set_unique_id(device_id)
            self._abort_if_unique_id_configured()
            self._picked = {"device_id": device_id, **self._found[device_id]}
            self._picked_profile = match_profile(profiles, self._picked["product_id"])
            return await self.async_step_key()
        options = []
        for dev_id, info in self._found.items():
            prof = match_profile(profiles, info["product_id"])
            label = f"{info['ip']}  ·  {prof['name'] if prof else 'unknown device'}  ·  {dev_id}"
            options.append(SelectOptionDict(value=dev_id, label=label))
        schema = vol.Schema(
            {
                vol.Required("device"): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST)
                )
            }
        )
        return self.async_show_form(step_id="pick", data_schema=schema)

    async def async_step_key(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Found by scan: IP, id, version known. Ask for name + local key."""
        info = self._picked
        prof = self._picked_profile
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
            error = await self.hass.async_add_executor_job(
                test_connection,
                info["ip"],
                info["device_id"],
                data[CONF_LOCAL_KEY],
                data[CONF_PROTOCOL_VERSION],
            )
            if error is None:
                self._device = {
                    CONF_NAME: data[CONF_NAME],
                    CONF_HOST: info["ip"],
                    CONF_DEVICE_ID: info["device_id"],
                    CONF_LOCAL_KEY: data[CONF_LOCAL_KEY],
                    CONF_PROTOCOL_VERSION: data[CONF_PROTOCOL_VERSION],
                }
                if prof is not None:  # known product: skip the profile step
                    return self.async_create_entry(
                        title=self._device[CONF_NAME],
                        data={**self._device, CONF_PROFILE: prof["id"]},
                    )
                return await self.async_step_profile()
            errors["base"] = error

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=prof["name"] if prof else "Tuya Lab Device"): str,
                vol.Required(CONF_LOCAL_KEY): str,
                vol.Required(CONF_PROTOCOL_VERSION, default=info["version"]): _version_selector(),
            }
        )
        return self.async_show_form(
            step_id="key",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
            description_placeholders={
                "host": info["ip"],
                "device_id": info["device_id"],
                "profile": prof["name"] if prof else "not recognised, you will choose one next",
            },
        )

    # ---- manual path ----------------------------------------------------
    def _manual_form(
        self, errors: dict[str, str] | None = None, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default="Tuya Lab Device"): str,
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_DEVICE_ID): str,
                vol.Required(CONF_LOCAL_KEY): str,
                vol.Required(
                    CONF_PROTOCOL_VERSION, default=DEFAULT_PROTOCOL_VERSION
                ): _version_selector(),
            }
        )
        return self.async_show_form(
            step_id="manual",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors or {},
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Step: device connection details typed in by hand."""
        if user_input is None:
            return self._manual_form()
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
            self._device = data
            return await self.async_step_profile()
        return self._manual_form({"base": error}, user_input)

    async def async_step_profile(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Step 2: choose the profile for this device."""
        profiles = await async_get_profiles(self.hass)
        if user_input is not None:
            return self.async_create_entry(
                title=self._device[CONF_NAME],
                data={**self._device, CONF_PROFILE: user_input[CONF_PROFILE]},
            )
        options = [
            SelectOptionDict(value=pid, label=p["name"]) for pid, p in profiles.items()
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_PROFILE): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                )
            }
        )
        return self.async_show_form(step_id="profile", data_schema=schema)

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


class TuyaLabOptionsFlow(OptionsFlow):
    """Options: how often the live sensors update."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_UPDATE_INTERVAL: int(user_input[CONF_UPDATE_INTERVAL])}
            )
        current = str(self.config_entry.options.get(CONF_UPDATE_INTERVAL, 0))
        schema = vol.Schema(
            {
                vol.Required(CONF_UPDATE_INTERVAL, default=current): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=v, label=l)
                            for v, l in UPDATE_INTERVAL_OPTIONS
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
