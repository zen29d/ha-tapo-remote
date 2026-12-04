"""UI setup: Tapo account login, then pick which sensors to add."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector, NumberSelectorConfig, NumberSelectorMode, SelectOptionDict, SelectSelector, SelectSelectorConfig,
    SelectSelectorMode, TextSelector, TextSelectorConfig, TextSelectorType,
)

from .api import AuthError, CloudError, MfaRequired, TapoCloud, b64
from .const import CONF_SCAN_MINUTES, CONF_SENSORS, DEFAULT_SCAN_MINUTES, DOMAIN

LOGIN_SCHEMA = vol.Schema({
    vol.Required(CONF_USERNAME): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
    vol.Required(CONF_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
})


def _masked_title(email: str) -> str:
    """Entry title without the full email (it shows in the UI and in screenshots)."""
    name, _, domain = email.partition("@")
    return f"Tapo ({name[:2]}…@{domain})" if domain else "Tapo"


def _sensor_options(things: list[dict]) -> list[SelectOptionDict]:
    return sorted((SelectOptionDict(value=t["thingName"], label=f"{b64(t.get('nickname'))} ({t.get('model')})")
                   for t in things if t.get("deviceType") == "SMART.TAPOSENSOR"), key=lambda o: o["label"])


def _sensor_schema(options: list[SelectOptionDict], default: list[str]) -> vol.Schema:
    return vol.Schema({vol.Required(CONF_SENSORS, default=default): SelectSelector(
        SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.LIST))})


class TapoRemoteConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._client: TapoCloud | None = None
        self._login: dict[str, str] = {}
        self._things: list[dict] = []

    async def _try_login(self, mfa: str | None = None) -> str | None:
        try:
            await self.hass.async_add_executor_job(self._client.login, mfa)
            self._things = await self.hass.async_add_executor_job(self._client.things)
        except MfaRequired:
            return "mfa"
        except AuthError:
            return "invalid_auth"
        except CloudError:
            return "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_USERNAME].strip().lower())
            self._abort_if_unique_id_configured()
            self._login = {CONF_USERNAME: user_input[CONF_USERNAME].strip(), CONF_PASSWORD: user_input[CONF_PASSWORD]}
            self._client = TapoCloud(self._login[CONF_USERNAME], self._login[CONF_PASSWORD])
            err = await self._try_login()
            if err == "mfa":
                return await self.async_step_mfa()
            if err is None:
                return await self.async_step_sensors()
            errors["base"] = err
        return self.async_show_form(step_id="user", data_schema=LOGIN_SCHEMA, errors=errors)

    async def async_step_mfa(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            err = await self._try_login(user_input["code"].strip())
            if err is None:
                return await self.async_step_sensors()
            errors["base"] = "invalid_auth" if err in ("mfa", "invalid_auth") else err
        return self.async_show_form(step_id="mfa", data_schema=vol.Schema({vol.Required("code"): str}), errors=errors)

    async def async_step_sensors(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        options = _sensor_options(self._things)
        if not options:
            return self.async_abort(reason="no_sensors")
        if user_input is not None and user_input.get(CONF_SENSORS):
            return self.async_create_entry(title=_masked_title(self._login[CONF_USERNAME]), data={
                **self._login, CONF_SENSORS: user_input[CONF_SENSORS], "state": dict(self._client.state)})
        return self.async_show_form(step_id="sensors", data_schema=_sensor_schema(options, []))

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            self._client = TapoCloud(entry.data[CONF_USERNAME], user_input[CONF_PASSWORD], entry.data.get("state"))
            err = await self._try_login(user_input.get("code") or None)
            if err is None:
                return self.async_update_reload_and_abort(entry, data={
                    **entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD], "state": dict(self._client.state)})
            errors["base"] = "mfa_sent" if err == "mfa" else err
        return self.async_show_form(step_id="reauth_confirm", errors=errors, data_schema=vol.Schema({
            vol.Required(CONF_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            vol.Optional("code"): str}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TapoRemoteOptionsFlow()


class TapoRemoteOptionsFlow(OptionsFlow):
    """Change which sensors are added."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = self.config_entry.runtime_data
        if user_input is not None:
            return self.async_create_entry(data={CONF_SENSORS: user_input[CONF_SENSORS],
                                                 CONF_SCAN_MINUTES: int(user_input[CONF_SCAN_MINUTES])})
        try:
            things = await self.hass.async_add_executor_job(coordinator.client.things)
        except CloudError:
            return self.async_abort(reason="cannot_connect")
        current = self.config_entry.options.get(CONF_SENSORS, self.config_entry.data.get(CONF_SENSORS, []))
        minutes = self.config_entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)
        schema = _sensor_schema(_sensor_options(things), current).extend({
            vol.Required(CONF_SCAN_MINUTES, default=minutes): NumberSelector(NumberSelectorConfig(
                min=1, max=60, step=1, unit_of_measurement="min", mode=NumberSelectorMode.BOX))})
        return self.async_show_form(step_id="init", data_schema=schema)
