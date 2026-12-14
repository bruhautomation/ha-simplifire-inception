"""Minimal client for the IntelliFire cloud API used by SimpliFire fireplaces.

The SimpliFire Inception is controlled through the same cloud service as the
IntelliFire app (iftapi.net). The calls here mirror the ones the app makes:
log in with the app account, list the account's fireplaces, poll a
fireplace's status, and post single ``name=value`` commands.
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://iftapi.net/a"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20)

# Command names accepted by the cloud "apppost" endpoint.
CMD_POWER = "power"
CMD_HEATER = "height"  # On the Inception the height field switches the heater.
# Seen on a real Inception: the remote's heat button sets height 0/1, and the
# thermostat sets height 1 while it heats. "pilot" is accepted and echoed by
# the cloud but the fireplace ignores it.
CMD_LIGHT = "light"
CMD_SETPOINT = "setpoint"  # Hundredths of a degree Celsius; 0 turns it off.
CMD_TIME_REMAINING = "time_remaining"  # Seconds; 0 cancels the timer.

COMMAND_RANGES: dict[str, tuple[int, int]] = {
    CMD_POWER: (0, 2),
    CMD_HEATER: (0, 1),
    CMD_LIGHT: (0, 3),
    CMD_SETPOINT: (0, 3725),
    CMD_TIME_REMAINING: (0, 10800),
}

# Where each command shows up in the poll response.
COMMAND_TO_POLL_KEY: dict[str, str] = {
    CMD_POWER: "power",
    CMD_HEATER: "height",
    CMD_LIGHT: "light",
    CMD_SETPOINT: "setpoint",
    CMD_TIME_REMAINING: "timeremaining",
}

# Poll fields this integration understands or knows to be unused on the
# Inception. Anything else is reported in diagnostics, because the Inception's
# backgrounds, sound effects, volume and screen brightness have no publicly
# documented cloud fields yet.
KNOWN_POLL_KEYS: frozenset[str] = frozenset(
    {
        "battery",
        "brand",
        "ecm_latency",
        "errors",
        "fanspeed",
        "feature_fan",
        "feature_light",
        "feature_thermostat",
        "firmware_version",
        "firmware_version_string",
        "height",
        "hot",
        "ipv4_address",
        "light",
        "name",
        "pilot",
        "power",
        "power_vent",
        "prepurge",
        "remote_connection_quality",
        "remote_downtime",
        "remote_uptime",
        "schedule_enable",
        "serial",
        "setpoint",
        "temperature",
        "timestamp",
        "thermostat",
        "timer",
        "timeremaining",
        "uptime",
    }
)

# Limits for the advanced send_command service.
RAW_COMMAND_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
RAW_VALUE_RANGE = (0, 10800)


class SimpliFireError(Exception):
    """Base error for the SimpliFire cloud client."""


class SimpliFireAuthError(SimpliFireError):
    """The account details were rejected."""


class SimpliFireConnectionError(SimpliFireError):
    """The cloud service could not be reached or answered unexpectedly."""


class SimpliFireCommandError(SimpliFireError):
    """The fireplace rejected a command."""


@dataclass(frozen=True)
class FireplaceInfo:
    """A fireplace registered to the account."""

    serial: str
    name: str
    brand: str


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


@dataclass
class InceptionState:
    """Status of an Inception, parsed from a poll response."""

    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def power(self) -> int:
        """Raw power value, which selects the display mode."""
        return _as_int(self.raw.get("power"))

    @property
    def heater_on(self) -> bool:
        """Whether the heater is running, by its switch or the thermostat."""
        return _as_int(self.raw.get("height")) >= 1

    @property
    def light_level(self) -> int:
        """Light level, 0 to 3."""
        return _as_int(self.raw.get("light"))

    @property
    def has_light(self) -> bool:
        """Whether the fireplace reports a light."""
        return _as_int(self.raw.get("feature_light")) == 1

    @property
    def has_thermostat(self) -> bool:
        """Whether the fireplace reports a thermostat."""
        return _as_int(self.raw.get("feature_thermostat"), 1) == 1

    @property
    def temperature_c(self) -> float | None:
        """Room temperature in Celsius, or None when there is no reading.

        The reading comes from a sensor inside the remote. The Inception only
        reports it while the thermostat is on and sends 0 otherwise, so 0
        means "no reading", not a room at 0 °C.
        """
        value = _as_int(self.raw.get("temperature"))
        return float(value) if value else None

    @property
    def thermostat_on(self) -> bool:
        """Whether the thermostat is controlling the heat."""
        return _as_int(self.raw.get("thermostat")) == 1

    @property
    def setpoint_c(self) -> float:
        """Thermostat target in Celsius (0 when off)."""
        return _as_int(self.raw.get("setpoint")) / 100

    @property
    def timer_on(self) -> bool:
        """Whether the sleep timer is running."""
        return _as_int(self.raw.get("timer")) == 1

    @property
    def time_remaining_s(self) -> int:
        """Seconds left on the sleep timer."""
        return _as_int(self.raw.get("timeremaining"))

    @property
    def errors(self) -> list[int]:
        """Error codes reported by the fireplace."""
        errors = self.raw.get("errors") or []
        if not isinstance(errors, list):
            return []
        return [_as_int(code) for code in errors]

    @property
    def firmware(self) -> str | None:
        """Firmware version string."""
        return self.raw.get("firmware_version_string") or self.raw.get(
            "firmware_version"
        )

    @property
    def unknown_fields(self) -> dict[str, Any]:
        """Poll fields this integration doesn't use yet."""
        return {k: v for k, v in self.raw.items() if k not in KNOWN_POLL_KEYS}

    def with_command(self, command: str, value: int) -> InceptionState:
        """Return a copy that reflects a command the cloud accepted."""
        raw = dict(self.raw)
        raw[COMMAND_TO_POLL_KEY[command]] = str(value)
        if command == CMD_SETPOINT:
            raw["thermostat"] = "1" if value > 0 else "0"
        elif command == CMD_TIME_REMAINING:
            raw["timer"] = "1" if value > 0 else "0"
        return InceptionState(raw)


class SimpliFireCloudClient:
    """Talks to iftapi.net with an IntelliFire app account.

    The session must have its own cookie jar: the service authenticates
    every call after login with cookies.
    """

    def __init__(
        self, session: aiohttp.ClientSession, username: str, password: str
    ) -> None:
        """Set up the client."""
        self._session = session
        self._username = username
        self._password = password
        self._logged_in = False
        self._login_lock = asyncio.Lock()

    async def async_login(self) -> None:
        """Log in and store the session cookies."""
        try:
            async with self._session.post(
                f"{BASE_URL}/login",
                data={"username": self._username, "password": self._password},
                timeout=REQUEST_TIMEOUT,
            ) as resp:
                if resp.status == 204:
                    self._logged_in = True
                    return
                if resp.status in (401, 403, 422):
                    raise SimpliFireAuthError("Login rejected")
                raise SimpliFireConnectionError(
                    f"Unexpected login response {resp.status}"
                )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise SimpliFireConnectionError(str(err)) from err

    async def _ensure_login(self) -> None:
        async with self._login_lock:
            if not self._logged_in:
                await self.async_login()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        timeout: aiohttp.ClientTimeout = REQUEST_TIMEOUT,
    ) -> aiohttp.ClientResponse:
        """Make an authenticated request, logging in again once on a 403."""
        await self._ensure_login()
        for attempt in range(2):
            try:
                resp = await self._session.request(
                    method,
                    f"{BASE_URL}/{path}",
                    data=data,
                    headers=headers,
                    timeout=timeout,
                )
                await resp.read()
            except (aiohttp.ClientError, TimeoutError) as err:
                raise SimpliFireConnectionError(str(err)) from err
            if resp.status == 403 and attempt == 0:
                _LOGGER.debug("Session expired, logging in again")
                self._logged_in = False
                await self._ensure_login()
                continue
            if resp.status == 403:
                raise SimpliFireAuthError("Not authorized")
            return resp
        raise SimpliFireAuthError("Not authorized")  # pragma: no cover

    async def _get_json(self, path: str) -> Any:
        resp = await self._request("GET", path)
        if resp.status != 200:
            raise SimpliFireConnectionError(f"GET {path} returned {resp.status}")
        try:
            return await resp.json(content_type=None)
        except ValueError as err:
            raise SimpliFireConnectionError(f"Bad JSON from {path}") from err

    async def async_get_fireplaces(self) -> list[FireplaceInfo]:
        """List every fireplace on the account."""
        locations = await self._get_json("enumlocations")
        fireplaces: list[FireplaceInfo] = []
        for location in locations.get("locations", []):
            location_id = location.get("location_id")
            if not location_id:
                continue
            listing = await self._get_json(f"enumfireplaces?location_id={location_id}")
            fireplaces.extend(
                FireplaceInfo(
                    serial=str(fp["serial"]),
                    name=str(fp.get("name") or "Fireplace"),
                    brand=str(fp.get("brand") or ""),
                )
                for fp in listing.get("fireplaces", [])
                if fp.get("serial")
            )
        return fireplaces

    async def async_poll(self, serial: str) -> InceptionState:
        """Read a fireplace's current status."""
        resp = await self._request("GET", f"{serial}//apppoll")
        if resp.status == 404:
            raise SimpliFireConnectionError("Fireplace not found on this account")
        if resp.status != 200:
            raise SimpliFireConnectionError(f"Poll returned {resp.status}")
        try:
            raw = await resp.json(content_type=None)
        except ValueError as err:
            raise SimpliFireConnectionError("Bad JSON from poll") from err
        if not isinstance(raw, dict):
            raise SimpliFireConnectionError("Unexpected poll response")
        return InceptionState(raw)

    async def async_long_poll(
        self, serial: str, etag: str | None, timeout_seconds: float
    ) -> tuple[InceptionState | None, str | None]:
        """Wait for the fireplace's status to change.

        The cloud holds the request open and answers 200 with the new status
        as soon as something changes, or 408 after about 57 seconds if nothing
        did. The Etag of each answer is sent back with the next request so the
        cloud knows which changes have been seen. Returns the new status (None
        for "no change") and the Etag to use next.
        """
        resp = await self._request(
            "GET",
            f"{serial}/applongpoll",
            headers={"If-None-Match": etag} if etag else None,
            timeout=aiohttp.ClientTimeout(total=timeout_seconds),
        )
        if resp.status == 408:
            return None, etag
        if resp.status != 200:
            raise SimpliFireConnectionError(f"Long poll returned {resp.status}")
        try:
            raw = await resp.json(content_type=None)
        except ValueError as err:
            raise SimpliFireConnectionError("Bad JSON from long poll") from err
        # Only trust an answer shaped like a status: anything else would
        # show the fireplace as off with every value at zero.
        if not isinstance(raw, dict) or "power" not in raw:
            raise SimpliFireConnectionError("Unexpected long poll response")
        return InceptionState(raw), resp.headers.get("Etag") or etag

    async def async_send_command(self, serial: str, command: str, value: int) -> None:
        """Send one command, for example ``power=2``."""
        low, high = COMMAND_RANGES[command]
        if not low <= value <= high:
            raise SimpliFireCommandError(
                f"{command}={value} is outside {low} to {high}"
            )
        await self._post_command(serial, command, value)

    async def async_send_raw_command(
        self, serial: str, command: str, value: int
    ) -> None:
        """Send a command this integration has no entity for.

        Only used by the advanced send_command service, to find out whether
        the Inception accepts commands for its menu-only settings.
        """
        if not RAW_COMMAND_PATTERN.match(command):
            raise SimpliFireCommandError(f"{command!r} is not a valid command name")
        low, high = RAW_VALUE_RANGE
        if not low <= value <= high:
            raise SimpliFireCommandError(f"{value} is outside {low} to {high}")
        await self._post_command(serial, command, value)

    async def _post_command(self, serial: str, command: str, value: int) -> None:
        resp = await self._request(
            "POST", f"{serial}//apppost", data=f"{command}={value}".encode()
        )
        if resp.status == 204:
            return
        if resp.status == 422:
            raise SimpliFireCommandError(f"Fireplace rejected {command}={value}")
        if resp.status == 404:
            raise SimpliFireConnectionError("Fireplace not found on this account")
        raise SimpliFireConnectionError(f"Command returned {resp.status}")
