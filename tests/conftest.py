"""Shared fixtures."""

from __future__ import annotations

import re
from collections.abc import Generator

import pytest
from aioresponses import aioresponses
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.simplifire_inception.const import (
    CONF_PUSH,
    CONF_SERIAL,
    DOMAIN,
)

SERIAL = "ABCDEF1234567890"
BASE = "https://iftapi.net/a"

# Shaped like a real IntelliFire poll; every value arrives as a string.
POLL = {
    "name": "Living Room",
    "temperature": "21",
    "battery": "0",
    "pilot": "0",
    "light": "0",
    "height": "0",
    "fanspeed": "0",
    "hot": "0",
    "power": "0",
    "thermostat": "0",
    "setpoint": "0",
    "timer": "0",
    "timeremaining": "0",
    "feature_light": "1",
    "feature_thermostat": "1",
    "feature_fan": "0",
    "power_vent": "0",
    "errors": [],
    "firmware_version_string": "1.2.3",
    "brand": "SimpliFire",
}

POLL_URL = re.compile(rf"^{BASE}/{SERIAL}/+apppoll$")
POST_URL = re.compile(rf"^{BASE}/{SERIAL}/+apppost$")
LONG_POLL_URL = re.compile(rf"^{BASE}/{SERIAL}/+applongpoll$")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components in every test."""
    return


@pytest.fixture
def mock_cloud() -> Generator[aioresponses]:
    """Mock iftapi.net."""
    with aioresponses() as mocked:
        yield mocked


def add_login(mock_cloud: aioresponses, status: int = 204, repeat: bool = True) -> None:
    """Mock the login call."""
    mock_cloud.post(f"{BASE}/login", status=status, repeat=repeat)


def add_listing(mock_cloud: aioresponses, serials: list[str]) -> None:
    """Mock one location holding the given fireplaces."""
    mock_cloud.get(
        f"{BASE}/enumlocations",
        payload={
            "locations": [{"location_id": "loc1", "location_name": "Home"}],
            "email_notifications_enabled": 0,
        },
        repeat=True,
    )
    mock_cloud.get(
        f"{BASE}/enumfireplaces?location_id=loc1",
        payload={
            "location_name": "Home",
            "fireplaces": [
                {
                    "serial": s,
                    "brand": "SimpliFire",
                    "name": f"Fireplace {i}",
                    "apikey": "x",
                    "power": "0",
                }
                for i, s in enumerate(serials, start=1)
            ],
        },
        repeat=True,
    )


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A configured Inception, polling only (see test_push.py for the rest)."""
    return MockConfigEntry(
        options={CONF_PUSH: False},
        domain=DOMAIN,
        title="Living Room",
        unique_id=SERIAL,
        data={
            CONF_USERNAME: "user@example.com",
            CONF_PASSWORD: "secret",
            CONF_SERIAL: SERIAL,
        },
    )


@pytest.fixture(autouse=True)
def no_command_delays(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip the real-world pauses between and after commands."""
    from custom_components.simplifire_inception import const

    monkeypatch.setattr(const, "THERMOSTAT_SECOND_WRITE_DELAY", 0)
    monkeypatch.setattr(const, "SEND_COMMAND_SETTLE_SECONDS", 0)
