"""Polling and command handling for the SimpliFire Inception."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from collections.abc import Awaitable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import const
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
    SETPOINT_TOLERANCE,
)

_LOGGER = logging.getLogger(__name__)

type InceptionConfigEntry = ConfigEntry[InceptionCoordinator]

PUSH_OFF = "off"
PUSH_LISTENING = "listening"


def diff_fields(before: dict[str, Any], after: dict[str, Any]) -> dict[str, list[Any]]:
    """Fields whose value changed, as [old, new].

    Leaves out private fields and ones that change on every poll.
    """
    skipped = REDACT_FIELDS | HISTORY_IGNORED_FIELDS
    return {
        key: [before.get(key), after.get(key)]
        for key in sorted(set(before) | set(after))
        if key not in skipped and before.get(key) != after.get(key)
    }


def command_took_effect(state: InceptionState, command: str, value: int) -> bool:
    """Whether a status shows the result of a command."""
    if command == CMD_SETPOINT:
        # Writing 0 turns the thermostat off and may leave the old target.
        if value == 0:
            return not state.thermostat_on
        reported = round(state.setpoint_c * 100)
        return state.thermostat_on and abs(reported - value) <= SETPOINT_TOLERANCE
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

    value: int
    deadline: datetime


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
        self._last_status: dict[str, Any] | None = None
        self._pending: dict[str, _Pending] = {}
        # Recent field changes and commands, newest last, for diagnostics.
        self.history: deque[dict[str, Any]] = deque(maxlen=HISTORY_SIZE)
        # Instant updates (long poll): what it is doing, for diagnostics.
        self.push_status: str = PUSH_OFF
        self.push_updates: int = 0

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

    @callback
    def async_clear_issues(self) -> None:
        """Remove this fireplace's repair issues, for an unload."""
        self._pending.clear()
        for command in COMMAND_TO_POLL_KEY:
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(command))

    async def _async_update_data(self) -> InceptionState:
        try:
            state = await self.client.async_poll(self.serial)
        except SimpliFireAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SimpliFireError as err:
            raise UpdateFailed(str(err)) from err
        self._handle_status(state, source="poll")
        return state

    def _handle_status(self, state: InceptionState, *, source: str) -> None:
        """Note what a fresh status from the cloud says."""
        if new := set(state.unknown_fields) - self._reported_unknown:
            self._reported_unknown |= new
            _LOGGER.info(
                "Inception reports status fields this integration doesn't use: %s. "
                "Please share the diagnostics download so they can be supported",
                ", ".join(sorted(new)),
            )
        if self._last_status is not None and (
            changes := diff_fields(self._last_status, state.raw)
        ):
            _LOGGER.debug("Fireplace reported changes (%s): %s", source, changes)
            self._record("changed", changes=changes)
        self._last_status = dict(state.raw)
        self._check_pending(state)

    def _check_pending(self, state: InceptionState) -> None:
        """Clear commands the fireplace now reports; flag ones it never did."""
        now = dt_util.utcnow()
        for command, pending in list(self._pending.items()):
            if command_took_effect(state, command, pending.value):
                del self._pending[command]
                ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(command))
                continue
            if command == CMD_HEATER and state.thermostat_on:
                # The thermostat decides when the heater runs, so the heater
                # going its own way here is not a failed command.
                del self._pending[command]
                continue
            if now < pending.deadline:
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

    async def _async_call[T](self, call: Awaitable[T]) -> T:
        """Run a cloud call, turning its errors into ones the user sees."""
        try:
            return await call
        except SimpliFireAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(f"SimpliFire login failed: {err}") from err
        except SimpliFireError as err:
            raise HomeAssistantError(f"SimpliFire command failed: {err}") from err

    async def async_send(self, command: str, value: int) -> None:
        """Send a command and show the result straight away.

        The cloud can take a few seconds to report a change, so the accepted
        value is applied locally. Later statuses check that the cloud kept it.
        """
        await self._async_call(
            self.client.async_send_command(self.serial, command, value)
        )
        self._record("sent", command=command, value=value)
        self._pending[command] = _Pending(
            value, dt_util.utcnow() + timedelta(seconds=const.CONFIRM_SECONDS)
        )
        self.async_set_updated_data(self.data.with_command(command, value))

    async def async_send_raw(self, command: str, value: int) -> dict[str, Any]:
        """Send a command with no entity, wait, and return what changed."""
        before = dict(self.data.raw)
        await self._async_call(
            self.client.async_send_raw_command(self.serial, command, value)
        )
        self._record("sent", command=command, value=value, raw=True)
        await asyncio.sleep(const.SEND_COMMAND_SETTLE_SECONDS)
        await self.async_refresh()
        return {
            "command": f"{command}={value}",
            "changed": diff_fields(before, self.data.raw),
        }

    @callback
    def async_start_push(self) -> None:
        """Start listening for changes, alongside the regular polling."""
        self.push_status = PUSH_LISTENING
        self.config_entry.async_create_background_task(
            self.hass, self._async_push_loop(), f"{DOMAIN}_push_{self.serial[-6:]}"
        )

    async def _async_push_loop(self) -> None:
        """Apply status changes the moment the cloud reports them.

        Regular polling carries on underneath, so whenever this is waiting,
        paused or stopped, Home Assistant is at most one poll behind.
        """
        etag: str | None = None
        failures = 0
        fast_answers = 0
        try:
            while True:
                started = time.monotonic()
                try:
                    state, etag = await self.client.async_long_poll(
                        self.serial, etag, const.LONG_POLL_TIMEOUT_SECONDS
                    )
                except SimpliFireAuthError:
                    # The regular poll will ask the user to sign in again.
                    self.push_status = "stopped: sign-in rejected"
                    return
                except SimpliFireError as err:
                    failures += 1
                    etag = None
                    delay = min(
                        const.PUSH_RETRY_MAX_SECONDS,
                        const.PUSH_RETRY_SECONDS * 2 ** (failures - 1),
                    )
                    self.push_status = f"retrying in {delay} s: {err}"
                    _LOGGER.debug("Long poll failed (%s); retrying in %s s", err, delay)
                    await asyncio.sleep(delay)
                    continue
                failures = 0
                self.push_status = PUSH_LISTENING
                if state is not None:
                    self.push_updates += 1
                    self._handle_status(state, source="push")
                    # Not async_set_updated_data: that would put off the next
                    # regular poll, and the polls must keep their own pace so
                    # a misbehaving long poll can never hold them back.
                    self.data = state
                    self.last_update_success = True
                    self.async_update_listeners()
                if time.monotonic() - started >= const.PUSH_FAST_SECONDS:
                    fast_answers = 0
                    continue
                fast_answers += 1
                if fast_answers >= const.PUSH_FAST_LIMIT:
                    fast_answers = 0
                    etag = None
                    self.push_status = (
                        f"paused for {const.PUSH_PAUSE_SECONDS} s: "
                        "the cloud isn't holding the long poll open"
                    )
                    _LOGGER.debug("Long poll keeps answering at once; pausing it")
                    await asyncio.sleep(const.PUSH_PAUSE_SECONDS)
                else:
                    # Never ask more than about once a second.
                    await asyncio.sleep(1)
        finally:
            if self.push_status == PUSH_LISTENING:
                self.push_status = PUSH_OFF
