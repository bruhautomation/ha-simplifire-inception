"""Config flow for the SimpliFire Inception integration."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import create_client
from .api import FireplaceInfo, SimpliFireAuthError, SimpliFireError
from .const import (
    CONF_POWER_FULL,
    CONF_POWER_LOGS,
    CONF_POWER_OFF,
    CONF_PUSH,
    CONF_SERIAL,
    DEFAULT_POWER_FULL,
    DEFAULT_POWER_LOGS,
    DEFAULT_POWER_OFF,
    DEFAULT_PUSH,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD, autocomplete="current-password"
            )
        ),
    }
)


class InceptionConfigFlow(ConfigFlow, domain=DOMAIN):
    """Sign in with the IntelliFire app account and pick the fireplace."""

    VERSION = 1

    def __init__(self) -> None:
        """Start a new flow."""
        self._username = ""
        self._password = ""
        self._fireplaces: dict[str, FireplaceInfo] = {}

    async def _async_fetch_fireplaces(
        self, username: str, password: str
    ) -> tuple[list[FireplaceInfo], str | None]:
        client = create_client(self.hass, username, password)
        try:
            await client.async_login()
            return await client.async_get_fireplaces(), None
        except SimpliFireAuthError:
            return [], "invalid_auth"
        except SimpliFireError:
            return [], "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected error signing in")
            return [], "unknown"

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the IntelliFire app account."""
        errors: dict[str, str] = {}
        if user_input is not None:
            fireplaces, error = await self._async_fetch_fireplaces(
                user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
            )
            if error:
                errors["base"] = error
            else:
                configured = self._async_current_ids(include_ignore=False)
                available = [fp for fp in fireplaces if fp.serial not in configured]
                if not fireplaces:
                    errors["base"] = "no_fireplaces"
                elif not available:
                    return self.async_abort(reason="already_configured")
                else:
                    self._username = user_input[CONF_USERNAME]
                    self._password = user_input[CONF_PASSWORD]
                    self._fireplaces = {fp.serial: fp for fp in available}
                    if len(available) == 1:
                        return await self._async_create(available[0])
                    return await self.async_step_pick_fireplace()

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_pick_fireplace(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose which fireplace on the account is the Inception."""
        if user_input is not None:
            return await self._async_create(self._fireplaces[user_input[CONF_SERIAL]])

        choices = {
            serial: f"{fp.name} ({serial[-6:]})"
            for serial, fp in self._fireplaces.items()
        }
        return self.async_show_form(
            step_id="pick_fireplace",
            data_schema=vol.Schema({vol.Required(CONF_SERIAL): vol.In(choices)}),
        )

    async def _async_create(self, fireplace: FireplaceInfo) -> ConfigFlowResult:
        await self.async_set_unique_id(fireplace.serial)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=fireplace.name,
            data={
                CONF_USERNAME: self._username,
                CONF_PASSWORD: self._password,
                CONF_SERIAL: fireplace.serial,
            },
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle a rejected login."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the account details again."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            fireplaces, error = await self._async_fetch_fireplaces(
                user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
            )
            if error:
                errors["base"] = error
            elif entry.data[CONF_SERIAL] not in {fp.serial for fp in fireplaces}:
                errors["base"] = "fireplace_missing"
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, {CONF_USERNAME: entry.data[CONF_USERNAME]}
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return InceptionOptionsFlow()


class InceptionOptionsFlow(OptionsFlow):
    """Display-mode values and instant updates."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            values = [
                int(user_input[key])
                for key in (CONF_POWER_OFF, CONF_POWER_LOGS, CONF_POWER_FULL)
            ]
            if len(set(values)) != len(values):
                errors["base"] = "duplicate_values"
            else:
                return self.async_create_entry(data=user_input)

        options = self.config_entry.options
        power_value = vol.All(vol.Coerce(int), vol.Range(min=0, max=2))
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_POWER_OFF,
                    default=options.get(CONF_POWER_OFF, DEFAULT_POWER_OFF),
                ): power_value,
                vol.Required(
                    CONF_POWER_LOGS,
                    default=options.get(CONF_POWER_LOGS, DEFAULT_POWER_LOGS),
                ): power_value,
                vol.Required(
                    CONF_POWER_FULL,
                    default=options.get(CONF_POWER_FULL, DEFAULT_POWER_FULL),
                ): power_value,
                vol.Required(
                    CONF_PUSH, default=options.get(CONF_PUSH, DEFAULT_PUSH)
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
