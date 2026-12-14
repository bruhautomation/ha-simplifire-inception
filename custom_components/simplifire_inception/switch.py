"""Switches for the SimpliFire Inception."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import CMD_HEATER, CMD_POWER, CMD_SETPOINT
from .const import DISPLAY_FULL, DISPLAY_OFF
from .coordinator import InceptionConfigEntry, InceptionCoordinator
from .entity import InceptionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InceptionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the fireplace and heater switches."""
    coordinator = entry.runtime_data
    async_add_entities(
        [InceptionFireplaceSwitch(coordinator), InceptionHeaterSwitch(coordinator)]
    )


class InceptionFireplaceSwitch(InceptionEntity, SwitchEntity):
    """Simple on/off for the flame display, handy for voice assistants.

    Turning on uses full flame; pick "logs only" with the display mode select.
    """

    _attr_name = None  # Uses the device name, e.g. "Living Room Fireplace".

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the switch."""
        super().__init__(coordinator, "fireplace")

    @property
    def is_on(self) -> bool:
        """Return whether the display is showing anything."""
        return (
            self.coordinator.data.power != self.coordinator.display_values[DISPLAY_OFF]
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the flame display on."""
        await self.coordinator.async_send(
            CMD_POWER, self.coordinator.display_values[DISPLAY_FULL]
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the flame display off."""
        await self.coordinator.async_send(
            CMD_POWER, self.coordinator.display_values[DISPLAY_OFF]
        )


class InceptionHeaterSwitch(InceptionEntity, SwitchEntity):
    """The heater on its own, like the remote's heat button.

    Sent to the cloud as the "height" field. It also shows on while the
    thermostat is heating.
    """

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the switch."""
        super().__init__(coordinator, "heater")

    @property
    def is_on(self) -> bool:
        """Return whether the heater is on."""
        return self.coordinator.data.heater_on

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the heater on."""
        await self.coordinator.async_send(CMD_HEATER, 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the heater off, and the thermostat with it.

        A thermostat left on would start the heater again, so "heater off"
        means the heat stops whichever way it was started.
        """
        if self.coordinator.data.thermostat_on:
            await self.coordinator.async_send(CMD_SETPOINT, 0)
        await self.coordinator.async_send(CMD_HEATER, 0)
