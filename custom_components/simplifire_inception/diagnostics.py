"""Diagnostics for the SimpliFire Inception."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import CONF_SERIAL, REDACT_FIELDS
from .coordinator import InceptionConfigEntry

TO_REDACT = {CONF_PASSWORD, CONF_USERNAME, CONF_SERIAL, *REDACT_FIELDS}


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
        # Every field the fireplace changed and every command sent since
        # Home Assistant started, newest last. Turning something on with the
        # remote or the IntelliFire app shows here as the field it changes.
        "history": async_redact_data(list(coordinator.history), TO_REDACT),
        # Whether changes arrive at once (long poll) or only by polling.
        "instant_updates": {
            "status": coordinator.push_status,
            "updates_received": coordinator.push_updates,
        },
    }
