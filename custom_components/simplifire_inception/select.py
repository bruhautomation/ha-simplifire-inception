"""Display mode select for the SimpliFire Inception."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import CMD_POWER
from .const import DISPLAY_MODES
from .coordinator import InceptionConfigEntry, InceptionCoordinator
from .entity import InceptionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InceptionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the display mode select."""
    async_add_entities([InceptionDisplaySelect(entry.runtime_data)])


class InceptionDisplaySelect(InceptionEntity, SelectEntity):
    """Off, logs only, or full flame."""

    _attr_options = DISPLAY_MODES

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the select."""
        super().__init__(coordinator, "display_mode")

    @property
    def current_option(self) -> str | None:
        """Return the current display mode."""
        return self.coordinator.display_mode

    async def async_select_option(self, option: str) -> None:
        """Change the display mode."""
        await self.coordinator.async_send(
            CMD_POWER, self.coordinator.display_values[option]
        )
