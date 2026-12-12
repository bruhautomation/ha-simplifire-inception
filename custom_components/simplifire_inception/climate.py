"""Thermostat for the SimpliFire Inception."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import const
from .api import CMD_HEATER, CMD_SETPOINT
from .const import DEFAULT_SETPOINT_C, MAX_SETPOINT_C, MIN_SETPOINT_C
from .coordinator import InceptionConfigEntry, InceptionCoordinator
from .entity import InceptionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InceptionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the thermostat if the fireplace has one."""
    coordinator = entry.runtime_data
    if coordinator.data.has_thermostat:
        async_add_entities([InceptionThermostat(coordinator)])


class InceptionThermostat(InceptionEntity, ClimateEntity):
    """Holds the room at a set temperature using the heater."""

    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = MIN_SETPOINT_C
    _attr_max_temp = MAX_SETPOINT_C
    _attr_target_temperature_step = 0.5

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the thermostat."""
        super().__init__(coordinator, "thermostat")
        data = coordinator.data
        self._last_setpoint = data.setpoint_c if data.setpoint_c else DEFAULT_SETPOINT_C

    @property
    def hvac_mode(self) -> HVACMode:
        """Return heat when the thermostat is on."""
        return HVACMode.HEAT if self.coordinator.data.thermostat_on else HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        """Heating while the heater runs, idle while it waits."""
        if not self.coordinator.data.thermostat_on:
            return HVACAction.OFF
        return (
            HVACAction.HEATING if self.coordinator.data.heater_on else HVACAction.IDLE
        )

    @property
    def current_temperature(self) -> float | None:
        """Return the room temperature."""
        return self.coordinator.data.temperature_c

    @property
    def target_temperature(self) -> float:
        """Return the target, or the last one used while off."""
        setpoint = self.coordinator.data.setpoint_c
        if setpoint:
            self._last_setpoint = setpoint
        return self._last_setpoint

    async def _async_set_setpoint(self, celsius: float) -> None:
        """Send a target, turning the thermostat on first if it is off.

        On the Inception, writing a target while the thermostat is off only
        turns the thermostat on and keeps the old target; a second write sets
        the new one. (Seen by an Inception owner testing the IntelliFire web
        interface; writing 0 turns the thermostat off.)
        """
        value = round(celsius * 100)
        was_on = self.coordinator.data.thermostat_on
        await self.coordinator.async_send(CMD_SETPOINT, value)
        if not was_on:
            await asyncio.sleep(const.THERMOSTAT_SECOND_WRITE_DELAY)
            await self.coordinator.async_send(CMD_SETPOINT, value)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set a new target; this also turns the thermostat on."""
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        self._last_setpoint = float(temperature)
        await self._async_set_setpoint(self._last_setpoint)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn the thermostat on or off."""
        if hvac_mode == HVACMode.HEAT:
            await self._async_set_setpoint(self._last_setpoint)
        else:
            heating = self.coordinator.data.heater_on
            await self.coordinator.async_send(CMD_SETPOINT, 0)
            # The remote's thermostat off also stops the heater; do the same
            # so the heat really stops.
            if heating:
                await self.coordinator.async_send(CMD_HEATER, 0)

    async def async_turn_on(self) -> None:
        """Turn the thermostat on."""
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        """Turn the thermostat off."""
        await self.async_set_hvac_mode(HVACMode.OFF)
