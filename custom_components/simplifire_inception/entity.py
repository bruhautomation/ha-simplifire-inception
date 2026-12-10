"""Base entity for the SimpliFire Inception."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import InceptionCoordinator


class InceptionEntity(CoordinatorEntity[InceptionCoordinator]):
    """Shared device details and unique IDs."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: InceptionCoordinator, key: str) -> None:
        """Set up the entity."""
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.serial}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.serial)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=coordinator.config_entry.title,
            serial_number=coordinator.serial,
            sw_version=coordinator.data.firmware,
        )
