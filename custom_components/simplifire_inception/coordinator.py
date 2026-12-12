"""Polling and command handling for the SimpliFire Inception."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    CMD_HEATER,
    CMD_SETPOINT,
    CMD_TIME_REMAINING,
    COMMAND_TO_POLL_KEY,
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
    CONFIRM_POLLS,
    DEFAULT_POWER_FULL,
    DEFAULT_POWER_LOGS,
    DEFAULT_POWER_OFF,
    DISPLAY_FULL,
    DISPLAY_LOGS,
    DISPLAY_OFF,
    DOMAIN,
    HISTORY_IGNORED_FIELDS,
    HISTORY_SIZE,
    REDACT_FIELDS,
    SCAN_INTERVAL,
    SEND_COMMAND_SETTLE_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

type InceptionConfigEntry = ConfigEntry[InceptionCoordinator]


def diff_fields(before: dict[str, Any], after: dict[str, Any]) -> dict[str, list[Any]]:
    """Fields whose value changed, as [old, new], without private fields."""
    return {
        key: [before.get(key), after.get(key)]
        for key in sorted(set(before) | set(after))
        if key not in REDACT_FIELDS and before.get(key) != after.get(key)
    }


def command_took_effect(state: InceptionState, command: str, value: int) -> bool:
    """Whether a poll shows the result of a command."""
    if command == CMD_SETPOINT:
        # Writing 0 turns the thermostat off and may leave the old target.
        if value == 0:
            return not state.thermostat_on
        return state.thermostat_on and round(state.setpoint_c * 100) == value
    if command == CMD_TIME_REMAINING:
        # The remaining time counts down, so only check the timer is running.
        return state.timer_on == (value > 0)
    reported = state.raw.get(COMMAND_TO_POLL_KEY[command])
    try:
        return int(float(reported)) == value
    except (TypeError, ValueError):
        return False


@dataclass
class _Pending:
    """A command waiting for the fireplace to report it."""

    command: str
    value: int
    polls_left: int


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
        self._last_poll: dict[str, Any] | None = None
        self._pending: dict[str, _Pending] = {}
        # Recent field changes and commands, newest last, for diagnostics.
        self.history: deque[dict[str, Any]] = deque(maxlen=HISTORY_SIZE)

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

    def _record(self, event: str, **details: Any) -> None:
        self.history.append(
            {"time": dt_util.utcnow().isoformat(), "event": event, **details}
        )

    def _issue_id(self, command: str) -> str:
        return f"not_confirmed_{self.config_entry.entry_id}_{command}"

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
        if self._last_poll is not None and (
            changes := {
                key: change
                for key, change in diff_fields(self._last_poll, state.raw).items()
                if key not in HISTORY_IGNORED_FIELDS
            }
        ):
            _LOGGER.debug("Fireplace reported changes: %s", changes)
            self._record("changed", changes=changes)
        self._last_poll = dict(state.raw)
        self._check_pending(state)
        return state

    def _check_pending(self, state: InceptionState) -> None:
        """Clear commands the fireplace now reports; flag ones it never did."""
        for command, pending in list(self._pending.items()):
            if command_took_effect(state, pending.command, pending.value):
                del self._pending[command]
                ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(command))
                continue
            pending.polls_left -= 1
            if pending.polls_left > 0:
                continue
            del self._pending[command]
            reported = state.raw.get(COMMAND_TO_POLL_KEY[command])
            _LOGGER.warning(
                "The cloud accepted %s=%s but the fireplace still reports %s=%s",
                command,
                pending.value,
                COMMAND_TO_POLL_KEY[command],
                reported,
            )
            self._record(
                "not_confirmed",
                command=command,
                value=pending.value,
                reported=reported,
            )
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._issue_id(command),
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=(
                    "heater_not_confirmed"
                    if command == CMD_HEATER
                    else "command_not_confirmed"
                ),
                translation_placeholders={
                    "name": self.config_entry.title,
                    "command": command,
                    "value": str(pending.value),
                    "reported": str(reported),
                },
            )

    async def async_send(self, command: str, value: int) -> None:
        """Send a command and show the result straight away.

        The cloud can take a few seconds to report a change, so the accepted
        value is applied locally. The next few regular polls check that the
        fireplace really made the change.
        """
        try:
            await self.client.async_send_command(self.serial, command, value)
        except SimpliFireAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(f"SimpliFire login failed: {err}") from err
        except SimpliFireError as err:
            raise HomeAssistantError(f"SimpliFire command failed: {err}") from err
        self._record("sent", command=command, value=value)
        self._pending[command] = _Pending(command, value, CONFIRM_POLLS)
        self.async_set_updated_data(self.data.with_command(command, value))

    async def async_send_raw(self, command: str, value: int) -> dict[str, Any]:
        """Send a command with no entity, wait, and return what changed."""
        before = dict(self.data.raw)
        try:
            await self.client.async_send_raw_command(self.serial, command, value)
        except SimpliFireAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(f"SimpliFire login failed: {err}") from err
        except SimpliFireError as err:
            raise HomeAssistantError(f"SimpliFire command failed: {err}") from err
        self._record("sent", command=command, value=value, raw=True)
        await asyncio.sleep(SEND_COMMAND_SETTLE_SECONDS)
        await self.async_refresh()
        return {
            "command": f"{command}={value}",
            "changed": diff_fields(before, self.data.raw),
        }
