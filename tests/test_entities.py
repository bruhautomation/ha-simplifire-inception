"""Entity and command tests."""

from __future__ import annotations

from urllib.parse import unquote

import pytest
from aioresponses import aioresponses
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .conftest import POLL, POLL_URL, POST_URL, add_login


def sent_commands(mock_cloud: aioresponses) -> list[str]:
    """Return the bodies posted to apppost, in order."""
    bodies = []
    for (method, url), calls in mock_cloud.requests.items():
        if method == "POST" and url.path.endswith("apppost"):
            bodies.extend(unquote(call.kwargs["data"].decode()) for call in calls)
    return bodies


async def setup(hass, mock_cloud, config_entry, poll=None, post_status=204):
    config_entry.add_to_hass(hass)
    add_login(mock_cloud)
    mock_cloud.get(POLL_URL, payload=poll or POLL, repeat=True)
    mock_cloud.post(POST_URL, status=post_status, repeat=True)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED


async def test_entities_created(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    await setup(hass, mock_cloud, config_entry)
    assert hass.states.get("select.living_room_display_mode").state == "off"
    assert hass.states.get("switch.living_room").state == STATE_OFF
    assert hass.states.get("switch.living_room_heater").state == STATE_OFF
    assert hass.states.get("climate.living_room_thermostat").state == "off"
    assert hass.states.get("light.living_room_light").state == STATE_OFF
    assert hass.states.get("number.living_room_sleep_timer").state == "0"
    assert hass.states.get("sensor.living_room_room_temperature").state == "21.0"
    assert hass.states.get("sensor.living_room_power_value").state == "0"
    assert hass.states.get("binary_sensor.living_room_problem").state == STATE_OFF


async def test_display_mode_sends_expected_power(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    """Full flame is power=1 and logs only is power=2 on a real Inception."""
    await setup(hass, mock_cloud, config_entry)
    await hass.services.async_call(
        "select",
        "select_option",
        {ATTR_ENTITY_ID: "select.living_room_display_mode", "option": "full_flame"},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["power=1"]
    assert hass.states.get("select.living_room_display_mode").state == "full_flame"
    assert hass.states.get("switch.living_room").state == STATE_ON

    await hass.services.async_call(
        "select",
        "select_option",
        {ATTR_ENTITY_ID: "select.living_room_display_mode", "option": "logs_only"},
        blocking=True,
    )
    assert sent_commands(mock_cloud)[-1] == "power=2"


async def test_fireplace_switch(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    await setup(hass, mock_cloud, config_entry)
    await hass.services.async_call(
        "switch", "turn_on", {ATTR_ENTITY_ID: "switch.living_room"}, blocking=True
    )
    await hass.services.async_call(
        "switch", "turn_off", {ATTR_ENTITY_ID: "switch.living_room"}, blocking=True
    )
    assert sent_commands(mock_cloud) == ["power=1", "power=0"]


async def test_heater_uses_height(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry)
    await hass.services.async_call(
        "switch",
        "turn_on",
        {ATTR_ENTITY_ID: "switch.living_room_heater"},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["height=1"]
    assert hass.states.get("switch.living_room_heater").state == STATE_ON


async def test_thermostat_heating_and_off(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    """While the thermostat heats, height is 1; turning it off stops the heat."""
    await setup(
        hass,
        mock_cloud,
        config_entry,
        poll={**POLL, "thermostat": "1", "setpoint": "2944", "height": "1"},
    )
    state = hass.states.get("climate.living_room_thermostat")
    assert state.attributes["hvac_action"] == "heating"
    assert hass.states.get("switch.living_room_heater").state == STATE_ON

    await hass.services.async_call(
        "climate",
        "set_hvac_mode",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "hvac_mode": "off"},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["setpoint=0", "height=0"]
    state = hass.states.get("climate.living_room_thermostat")
    assert state.state == "off"
    assert state.attributes["hvac_action"] == "off"


async def test_thermostat_idle(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    await setup(
        hass,
        mock_cloud,
        config_entry,
        poll={**POLL, "thermostat": "1", "setpoint": "2100", "height": "0"},
    )
    state = hass.states.get("climate.living_room_thermostat")
    assert state.attributes["hvac_action"] == "idle"


async def test_thermostat(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    await setup(hass, mock_cloud, config_entry)
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "temperature": 22.5},
        blocking=True,
    )
    state = hass.states.get("climate.living_room_thermostat")
    assert state.state == "heat"
    assert state.attributes["temperature"] == 22.5

    await hass.services.async_call(
        "climate",
        "set_hvac_mode",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "hvac_mode": "off"},
        blocking=True,
    )
    await hass.services.async_call(
        "climate",
        "set_hvac_mode",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "hvac_mode": "heat"},
        blocking=True,
    )
    # Turning on from off writes twice: the first write only turns the
    # thermostat on, the second sets the target.
    assert sent_commands(mock_cloud) == [
        "setpoint=2250",
        "setpoint=2250",
        "setpoint=0",
        "setpoint=2250",
        "setpoint=2250",
    ]


async def test_thermostat_single_write_when_on(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(
        hass,
        mock_cloud,
        config_entry,
        poll={**POLL, "thermostat": "1", "setpoint": "2100"},
    )
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "temperature": 23},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["setpoint=2300"]


async def test_zero_room_temperature_is_unknown(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry, poll={**POLL, "temperature": "0"})
    assert hass.states.get("sensor.living_room_room_temperature").state == "unknown"
    climate = hass.states.get("climate.living_room_thermostat")
    assert climate.attributes["current_temperature"] is None


async def test_light_levels(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    await setup(hass, mock_cloud, config_entry)
    await hass.services.async_call(
        "light",
        "turn_on",
        {ATTR_ENTITY_ID: "light.living_room_light", "brightness": 90},
        blocking=True,
    )
    await hass.services.async_call(
        "light", "turn_on", {ATTR_ENTITY_ID: "light.living_room_light"}, blocking=True
    )
    await hass.services.async_call(
        "light", "turn_off", {ATTR_ENTITY_ID: "light.living_room_light"}, blocking=True
    )
    assert sent_commands(mock_cloud) == ["light=2", "light=3", "light=0"]


async def test_sleep_timer(hass: HomeAssistant, mock_cloud, config_entry) -> None:
    await setup(hass, mock_cloud, config_entry)
    await hass.services.async_call(
        "number",
        "set_value",
        {ATTR_ENTITY_ID: "number.living_room_sleep_timer", "value": 45},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["time_remaining=2700"]
    assert hass.states.get("number.living_room_sleep_timer").state == "45"


async def test_rejected_command_raises(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry, post_status=422)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "switch", "turn_on", {ATTR_ENTITY_ID: "switch.living_room"}, blocking=True
        )
    assert hass.states.get("switch.living_room").state == STATE_OFF


async def test_unknown_power_value(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry, poll={**POLL, "power": "7"})
    assert hass.states.get("select.living_room_display_mode").state == "unknown"
    assert hass.states.get("sensor.living_room_power_value").state == "7"


async def test_problem_sensor_ignores_fan_delay(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry, poll={**POLL, "errors": [6]})
    assert hass.states.get("binary_sensor.living_room_problem").state == STATE_OFF


async def test_problem_sensor_fault(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry, poll={**POLL, "errors": [642]})
    state = hass.states.get("binary_sensor.living_room_problem")
    assert state.state == STATE_ON
    assert state.attributes["error_codes"] == [642]


async def test_no_light_no_thermostat(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(
        hass,
        mock_cloud,
        config_entry,
        poll={**POLL, "feature_light": "0", "feature_thermostat": "0"},
    )
    assert hass.states.get("light.living_room_light") is None
    assert hass.states.get("climate.living_room_thermostat") is None


async def test_auth_failure_starts_reauth(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    config_entry.add_to_hass(hass)
    add_login(mock_cloud, status=403)
    assert not await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_cloud_down_retries(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    config_entry.add_to_hass(hass)
    add_login(mock_cloud)
    mock_cloud.get(POLL_URL, status=500, repeat=True)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_expired_session_logs_in_again(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    config_entry.add_to_hass(hass)
    add_login(mock_cloud)
    mock_cloud.get(POLL_URL, status=403)
    mock_cloud.get(POLL_URL, payload=POLL, repeat=True)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED
    logins = [
        c for (m, u), c in mock_cloud.requests.items() if u.path.endswith("/login")
    ]
    assert len(logins[0]) == 2


async def test_diagnostics_redacts(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    from custom_components.simplifire_inception.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await setup(hass, mock_cloud, config_entry)
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diag["entry"]["password"] == "**REDACTED**"
    assert diag["entry"]["username"] == "**REDACTED**"
    assert diag["raw_poll"]["power"] == "0"


async def test_sleep_timer_rounds_to_15_minutes(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    """The Inception menu offers 15 to 120 minutes in 15-minute steps."""
    await setup(hass, mock_cloud, config_entry)
    state = hass.states.get("number.living_room_sleep_timer")
    assert state.attributes["max"] == 120
    assert state.attributes["step"] == 15
    await hass.services.async_call(
        "number",
        "set_value",
        {ATTR_ENTITY_ID: "number.living_room_sleep_timer", "value": 50},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["time_remaining=2700"]


async def test_thermostat_range_matches_manual(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry)
    state = hass.states.get("climate.living_room_thermostat")
    assert state.attributes["min_temp"] == 6
    # 99 °F, the top of the remote's range, is 37.22 °C (shown to one decimal).
    assert state.attributes["max_temp"] == 37.2
    await hass.services.async_call(
        "climate",
        "set_temperature",
        {ATTR_ENTITY_ID: "climate.living_room_thermostat", "temperature": 37.22},
        blocking=True,
    )
    assert sent_commands(mock_cloud)[-1] == "setpoint=3722"


async def test_heater_off_also_turns_thermostat_off(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(
        hass,
        mock_cloud,
        config_entry,
        poll={**POLL, "thermostat": "1", "setpoint": "2944", "height": "1"},
    )
    await hass.services.async_call(
        "switch",
        "turn_off",
        {ATTR_ENTITY_ID: "switch.living_room_heater"},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["setpoint=0", "height=0"]
    assert hass.states.get("climate.living_room_thermostat").state == "off"


async def test_send_command_service(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry)
    await hass.services.async_call(
        "simplifire_inception",
        "send_command",
        {"config_entry_id": config_entry.entry_id, "command": "background", "value": 3},
        blocking=True,
    )
    assert sent_commands(mock_cloud) == ["background=3"]


async def test_send_command_service_rejects_bad_names(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "simplifire_inception",
            "send_command",
            {
                "config_entry_id": config_entry.entry_id,
                "command": "power=2&pilot",
                "value": 1,
            },
            blocking=True,
        )
    assert sent_commands(mock_cloud) == []


async def test_send_command_service_unknown_entry(
    hass: HomeAssistant, mock_cloud, config_entry
) -> None:
    await setup(hass, mock_cloud, config_entry)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "simplifire_inception",
            "send_command",
            {"config_entry_id": "nope", "command": "power", "value": 1},
            blocking=True,
        )


async def test_unknown_fields_reported(
    hass: HomeAssistant, mock_cloud, config_entry, caplog
) -> None:
    from custom_components.simplifire_inception.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await setup(
        hass, mock_cloud, config_entry, poll={**POLL, "background": "4", "volume": "2"}
    )
    assert "background, volume" in caplog.text
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diag["unrecognized_fields"] == {"background": "4", "volume": "2"}
