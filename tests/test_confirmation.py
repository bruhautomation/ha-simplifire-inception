"""Command confirmation, change history and the send_command result."""

from __future__ import annotations

from aioresponses import CallbackResult
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.simplifire_inception.const import DOMAIN
from custom_components.simplifire_inception.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import POLL, POLL_URL, POST_URL, add_login


async def setup_live(hass, mock_cloud, config_entry) -> dict:
    """Set up with a poll response the test can change between polls."""
    status: dict = dict(POLL)
    config_entry.add_to_hass(hass)
    add_login(mock_cloud)
    mock_cloud.get(
        POLL_URL,
        callback=lambda url, **kwargs: CallbackResult(
            payload={k: v for k, v in status.items() if not k.startswith("_")}
        ),
        repeat=True,
    )

    def accept(url, **kwargs):
        # A test can set status["_on_post"] to change what the next poll shows.
        status.update(status.pop("_on_post", {}))
        return CallbackResult(status=204)

    mock_cloud.post(POST_URL, callback=accept, repeat=True)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return status


def issue_id(config_entry, command: str) -> str:
    return f"not_confirmed_{config_entry.entry_id}_{command}"


async def turn_heater_on(hass: HomeAssistant) -> None:
    await hass.services.async_call(
        "switch",
        "turn_on",
        {ATTR_ENTITY_ID: "switch.living_room_heater"},
        blocking=True,
    )


async def test_heater_that_never_reports_raises_issue(
    hass: HomeAssistant, mock_cloud, config_entry, freezer
) -> None:
    status = await setup_live(hass, mock_cloud, config_entry)
    coordinator = config_entry.runtime_data
    await turn_heater_on(hass)

    registry = ir.async_get(hass)
    # The cloud gets 45 seconds to report the change, however often it's asked.
    for _ in range(5):
        await coordinator.async_refresh()
    assert registry.async_get_issue(DOMAIN, issue_id(config_entry, "height")) is None
    freezer.tick(46)
    await coordinator.async_refresh()

    issue = registry.async_get_issue(DOMAIN, issue_id(config_entry, "height"))
    assert issue is not None
    assert issue.translation_key == "heater_not_confirmed"
    # The switch shows what the fireplace reports, not what was asked.
    assert hass.states.get("switch.living_room_heater").state == "off"

    # Once the fireplace reports the heater on, the issue clears.
    await turn_heater_on(hass)
    status["height"] = "1"
    await coordinator.async_refresh()
    assert registry.async_get_issue(DOMAIN, issue_id(config_entry, "height")) is None


async def test_confirmed_command_raises_no_issue(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    status = await setup_live(hass, mock_cloud, config_entry)
    coordinator = config_entry.runtime_data
    await turn_heater_on(hass)
    status["height"] = "1"
    for _ in range(4):
        await coordinator.async_refresh()
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, issue_id(config_entry, "height"))
        is None
    )


async def test_thermostat_off_is_confirmed_by_thermostat_field(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    status = await setup_live(hass, mock_cloud, config_entry)
    status.update(thermostat="1", setpoint="2200")
    coordinator = config_entry.runtime_data
    await coordinator.async_refresh()
    await hass.services.async_call(
        "climate",
        "set_hvac_mode",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "hvac_mode": "off"},
        blocking=True,
    )
    # The fireplace turns the thermostat off but keeps the old target.
    status["thermostat"] = "0"
    for _ in range(4):
        await coordinator.async_refresh()
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, issue_id(config_entry, "setpoint"))
        is None
    )


async def test_history_shows_changes_made_elsewhere(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    status = await setup_live(hass, mock_cloud, config_entry)
    coordinator = config_entry.runtime_data
    # Someone turns the heater on with the remote; the serial changes too,
    # which must not appear in the download.
    status.update(height="1", serial="SECRET", timestamp=1797094931)
    await coordinator.async_refresh()
    await turn_heater_on(hass)

    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    events = diag["history"]
    assert events[0]["event"] == "changed"
    # timestamp changes on every poll and is left out.
    assert events[0]["changes"] == {"height": ["0", "1"]}
    assert events[1]["event"] == "sent"
    assert events[1]["command"] == "height"
    assert "SECRET" not in str(diag)


async def test_send_command_returns_changes(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    status = await setup_live(hass, mock_cloud, config_entry)
    status["_on_post"] = {"pilot": "1", "timestamp": 1797094931}
    result = await hass.services.async_call(
        DOMAIN,
        "send_command",
        {"config_entry_id": config_entry.entry_id, "command": "pilot", "value": 1},
        blocking=True,
        return_response=True,
    )
    # timestamp changes on every poll and is not a result of the command.
    assert result == {"command": "pilot=1", "changed": {"pilot": ["0", "1"]}}


async def test_rounded_thermostat_target_counts_as_set(
    hass: HomeAssistant, mock_cloud, config_entry, freezer
) -> None:
    """The remote works in whole °F, so the fireplace may round a target."""
    status = await setup_live(hass, mock_cloud, config_entry)
    coordinator = config_entry.runtime_data
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "temperature": 22.5},
        blocking=True,
    )
    status.update(thermostat="1", setpoint="2222")  # 72 °F
    freezer.tick(46)
    await coordinator.async_refresh()
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, issue_id(config_entry, "setpoint"))
        is None
    )


async def test_heater_under_thermostat_control_raises_no_issue(
    hass: HomeAssistant, mock_cloud, config_entry, freezer
) -> None:
    """With the thermostat on and the room warm, the heater stays off."""
    status = await setup_live(hass, mock_cloud, config_entry)
    status.update(thermostat="1", setpoint="2100")
    coordinator = config_entry.runtime_data
    await coordinator.async_refresh()
    await turn_heater_on(hass)
    freezer.tick(46)
    await coordinator.async_refresh()
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, issue_id(config_entry, "height"))
        is None
    )


async def test_unload_clears_issues(
    hass: HomeAssistant, mock_cloud, config_entry, freezer
) -> None:
    await setup_live(hass, mock_cloud, config_entry)
    coordinator = config_entry.runtime_data
    await turn_heater_on(hass)
    freezer.tick(46)
    await coordinator.async_refresh()
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, issue_id(config_entry, "height"))
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert registry.async_get_issue(DOMAIN, issue_id(config_entry, "height")) is None
