"""Problem sensor for the SimpliFire Inception."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import INFORMATIONAL_ERROR_CODES
from .coordinator import InceptionConfigEntry, InceptionCoordinator
from .entity import InceptionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InceptionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the problem sensor."""
    async_add_entities([InceptionProblemSensor(entry.runtime_data)])


class InceptionProblemSensor(InceptionEntity, BinarySensorEntity):
    """On when the fireplace reports an error code."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "problem")

    def _faults(self) -> list[int]:
        return [
            code
            for code in self.coordinator.data.errors
            if code not in INFORMATIONAL_ERROR_CODES
        ]

    @property
    def is_on(self) -> bool:
        """Return whether there is a fault."""
        return bool(self._faults())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the raw error codes."""
        return {"error_codes": self.coordinator.data.errors}
