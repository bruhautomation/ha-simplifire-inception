"""Sleep timer for the SimpliFire Inception."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import CMD_TIME_REMAINING
from .const import MAX_TIMER_MINUTES, TIMER_STEP_MINUTES
from .coordinator import InceptionConfigEntry, InceptionCoordinator
from .entity import InceptionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InceptionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sleep timer."""
    async_add_entities([InceptionSleepTimer(entry.runtime_data)])


class InceptionSleepTimer(InceptionEntity, NumberEntity):
    """Minutes until the fireplace turns itself off; 0 cancels."""

    _attr_native_min_value = 0
    _attr_native_max_value = MAX_TIMER_MINUTES
    _attr_native_step = TIMER_STEP_MINUTES
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the timer."""
        super().__init__(coordinator, "sleep_timer")

    @property
    def native_value(self) -> int:
        """Return the minutes left, rounded up."""
        data = self.coordinator.data
        if not data.timer_on:
            return 0
        return -(-data.time_remaining_s // 60)

    async def async_set_native_value(self, value: float) -> None:
        """Start, change or cancel the timer (rounded to 15-minute steps)."""
        value = round(value / TIMER_STEP_MINUTES) * TIMER_STEP_MINUTES
        await self.coordinator.async_send(CMD_TIME_REMAINING, int(value) * 60)
