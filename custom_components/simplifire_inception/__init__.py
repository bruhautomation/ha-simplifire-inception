"""The SimpliFire Inception integration."""

from __future__ import annotations

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import SimpliFireCloudClient
from .const import (
    ATTR_COMMAND,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_VALUE,
    CONF_PUSH,
    DEFAULT_PUSH,
    DOMAIN,
    SERVICE_SEND_COMMAND,
)
from .coordinator import InceptionConfigEntry, InceptionCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SEND_COMMAND_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_COMMAND): cv.string,
        vol.Required(ATTR_VALUE): vol.All(vol.Coerce(int), vol.Range(min=0, max=10800)),
    }
)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the advanced send_command service."""

    async def _send_command(call: ServiceCall) -> ServiceResponse:
        entry = hass.config_entries.async_get_entry(call.data[ATTR_CONFIG_ENTRY_ID])
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="entry_not_loaded"
            )
        coordinator: InceptionCoordinator = entry.runtime_data
        return await coordinator.async_send_raw(
            call.data[ATTR_COMMAND].strip().lower(), call.data[ATTR_VALUE]
        )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_COMMAND,
        _send_command,
        schema=SEND_COMMAND_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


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
