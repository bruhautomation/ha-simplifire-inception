"""The SimpliFire Inception integration."""

from __future__ import annotations

import aiohttp
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import SimpliFireCloudClient
from .const import CONF_PUSH, DEFAULT_PUSH
from .coordinator import InceptionConfigEntry, InceptionCoordinator

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


def create_client(
    hass: HomeAssistant, username: str, password: str
) -> SimpliFireCloudClient:
    """Create a cloud client with its own cookie jar."""
    session = async_create_clientsession(hass, cookie_jar=aiohttp.CookieJar())
    return SimpliFireCloudClient(session, username, password)


async def async_setup_entry(hass: HomeAssistant, entry: InceptionConfigEntry) -> bool:
    """Set up a SimpliFire Inception from a config entry."""
    client = create_client(hass, entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD])
    coordinator = InceptionCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    if entry.options.get(CONF_PUSH, DEFAULT_PUSH):
        coordinator.async_start_push()
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: InceptionConfigEntry
) -> None:
    """Reload so the new options take effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: InceptionConfigEntry) -> bool:
    """Unload a config entry."""
    entry.runtime_data.async_clear_issues()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
