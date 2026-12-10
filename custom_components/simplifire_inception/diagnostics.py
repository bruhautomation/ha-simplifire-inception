"""Diagnostics for the SimpliFire Inception."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import CONF_SERIAL
from .coordinator import InceptionConfigEntry

TO_REDACT = {CONF_PASSWORD, CONF_USERNAME, CONF_SERIAL, "serial", "ipv4_address"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: InceptionConfigEntry
) -> dict[str, Any]:
    """Return the raw poll data and settings, without account details."""
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "display_mode": coordinator.display_mode,
        "raw_poll": async_redact_data(coordinator.data.raw, TO_REDACT),
        "unrecognized_fields": async_redact_data(
            coordinator.data.unknown_fields, TO_REDACT
        ),
    }
