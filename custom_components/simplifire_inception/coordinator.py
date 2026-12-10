"""Polling and command handling for the SimpliFire Inception."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    InceptionState,
    SimpliFireAuthError,
    SimpliFireCloudClient,
    SimpliFireError,
)
from .const import (
    CONF_POWER_FULL,
    CONF_POWER_LOGS,
    CONF_POWER_OFF,
    CONF_SERIAL,
    DEFAULT_POWER_FULL,
    DEFAULT_POWER_LOGS,
    DEFAULT_POWER_OFF,
    DISPLAY_FULL,
    DISPLAY_LOGS,
    DISPLAY_OFF,
    DOMAIN,
    SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type InceptionConfigEntry = ConfigEntry[InceptionCoordinator]


class InceptionCoordinator(DataUpdateCoordinator[InceptionState]):
    """Polls one Inception and sends its commands."""

    config_entry: InceptionConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: InceptionConfigEntry,
        client: SimpliFireCloudClient,
    ) -> None:
        """Set up the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.serial: str = entry.data[CONF_SERIAL]
        self._reported_unknown: set[str] = set()

    @property
    def display_values(self) -> dict[str, int]:
        """Raw power value for each display mode, from the options."""
        options = self.config_entry.options
        return {
            DISPLAY_OFF: int(options.get(CONF_POWER_OFF, DEFAULT_POWER_OFF)),
            DISPLAY_LOGS: int(options.get(CONF_POWER_LOGS, DEFAULT_POWER_LOGS)),
            DISPLAY_FULL: int(options.get(CONF_POWER_FULL, DEFAULT_POWER_FULL)),
        }

    @property
    def display_mode(self) -> str | None:
        """Current display mode, or None if the power value is unrecognised."""
        power = self.data.power
        for mode, value in self.display_values.items():
            if value == power:
                return mode
        return None

    async def _async_update_data(self) -> InceptionState:
        try:
            state = await self.client.async_poll(self.serial)
        except SimpliFireAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SimpliFireError as err:
            raise UpdateFailed(str(err)) from err
        if new := set(state.unknown_fields) - self._reported_unknown:
            self._reported_unknown |= new
            _LOGGER.info(
                "Inception reports status fields this integration doesn't use: %s. "
                "Please share the diagnostics download so they can be supported",
                ", ".join(sorted(new)),
            )
        return state

    async def async_send(self, command: str, value: int) -> None:
        """Send a command and show the result straight away.

        The cloud can take a few seconds to report a change, so the accepted
        value is applied locally and the next regular poll confirms it.
        """
        try:
            await self.client.async_send_command(self.serial, command, value)
        except SimpliFireAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(f"SimpliFire login failed: {err}") from err
        except SimpliFireError as err:
            raise HomeAssistantError(f"SimpliFire command failed: {err}") from err
        self.async_set_updated_data(self.data.with_command(command, value))

    async def async_send_raw(self, command: str, value: int) -> None:
        """Send a command with no entity, then re-read the status."""
        try:
            await self.client.async_send_raw_command(self.serial, command, value)
        except SimpliFireAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(f"SimpliFire login failed: {err}") from err
        except SimpliFireError as err:
            raise HomeAssistantError(f"SimpliFire command failed: {err}") from err
        await self.async_request_refresh()
