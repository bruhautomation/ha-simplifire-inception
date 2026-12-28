"""Config and options flow tests."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.selector import TextSelector, TextSelectorType

from custom_components.simplifire_inception.const import (
    CONF_POWER_FULL,
    CONF_POWER_LOGS,
    CONF_POWER_OFF,
    CONF_PUSH,
    CONF_SERIAL,
    DOMAIN,
)

from .conftest import POLL, POLL_URL, SERIAL, add_listing, add_login

USER = {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"}


async def test_single_fireplace_creates_entry(hass: HomeAssistant, mock_cloud) -> None:
    add_login(mock_cloud)
    add_listing(mock_cloud, [SERIAL])
    mock_cloud.get(POLL_URL, payload=POLL, repeat=True)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Fireplace 1"
    assert result["data"] == {**USER, CONF_SERIAL: SERIAL}
    assert result["result"].unique_id == SERIAL


def assert_password_field(result) -> None:
    """The form asks for the password with a password selector."""
    field = result["data_schema"].schema[CONF_PASSWORD]
    assert isinstance(field, TextSelector)
    assert field.config["type"] == TextSelectorType.PASSWORD


async def test_password_is_a_password_field(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert_password_field(result)
    config_entry.add_to_hass(hass)
    assert_password_field(await config_entry.start_reauth_flow(hass))


async def test_pick_between_fireplaces(hass: HomeAssistant, mock_cloud) -> None:
    add_login(mock_cloud)
    add_listing(mock_cloud, ["GAS0000000000001", SERIAL])
    mock_cloud.get(POLL_URL, payload=POLL, repeat=True)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "pick_fireplace"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SERIAL: SERIAL}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_SERIAL] == SERIAL


async def test_bad_password(hass: HomeAssistant, mock_cloud) -> None:
    add_login(mock_cloud, status=403)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_no_fireplaces(hass: HomeAssistant, mock_cloud) -> None:
    add_login(mock_cloud)
    add_listing(mock_cloud, [])
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["errors"] == {"base": "no_fireplaces"}


async def test_cloud_down(hass: HomeAssistant, mock_cloud) -> None:
    add_login(mock_cloud, status=500)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_already_configured(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    config_entry.add_to_hass(hass)
    add_login(mock_cloud)
    add_listing(mock_cloud, [SERIAL])
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    config_entry.add_to_hass(hass)
    add_login(mock_cloud)
    add_listing(mock_cloud, [SERIAL])
    mock_cloud.get(POLL_URL, payload=POLL, repeat=True)

    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "new"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_PASSWORD] == "new"


async def test_options_mapping(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    config_entry.add_to_hass(hass)
    add_login(mock_cloud)
    mock_cloud.get(POLL_URL, payload=POLL, repeat=True)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_POWER_OFF: 0, CONF_POWER_LOGS: 0, CONF_POWER_FULL: 1, CONF_PUSH: False},
    )
    assert result["errors"] == {"base": "duplicate_values"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        # Instant updates is a yes/no and must not count as a duplicate of 0/1.
        {CONF_POWER_OFF: 1, CONF_POWER_LOGS: 2, CONF_POWER_FULL: 0, CONF_PUSH: False},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert config_entry.options[CONF_POWER_OFF] == 1
