"""Sensors for the SimpliFire Inception."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import InceptionConfigEntry, InceptionCoordinator
from .entity import InceptionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InceptionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            InceptionTemperatureSensor(coordinator),
            InceptionTimerSensor(coordinator),
            InceptionPowerValueSensor(coordinator),
        ]
    )


class InceptionTemperatureSensor(InceptionEntity, SensorEntity):
    """Room temperature measured by the fireplace."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "temperature")

    @property
    def native_value(self) -> float | None:
        """Return the temperature."""
        return self.coordinator.data.temperature_c


class InceptionTimerSensor(InceptionEntity, SensorEntity):
    """Time left on the sleep timer."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "timer_remaining")

    @property
    def native_value(self) -> int:
        """Return the seconds left (0 when the timer is off)."""
        data = self.coordinator.data
        return data.time_remaining_s if data.timer_on else 0


class InceptionPowerValueSensor(InceptionEntity, SensorEntity):
    """The raw power value, to check the display-mode mapping."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "power_value")

    @property
    def native_value(self) -> int:
        """Return the raw power value."""
        return self.coordinator.data.power
