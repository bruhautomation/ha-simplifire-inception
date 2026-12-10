"""Light for the SimpliFire Inception."""

from __future__ import annotations

import math
from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import CMD_LIGHT
from .coordinator import InceptionConfigEntry, InceptionCoordinator
from .entity import InceptionEntity

LIGHT_LEVELS = 3


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InceptionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the light if the fireplace reports one."""
    coordinator = entry.runtime_data
    if coordinator.data.has_light:
        async_add_entities([InceptionLight(coordinator)])


class InceptionLight(InceptionEntity, LightEntity):
    """Fireplace light with three brightness levels."""

    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, coordinator: InceptionCoordinator) -> None:
        """Set up the light."""
        super().__init__(coordinator, "light")

    @property
    def is_on(self) -> bool:
        """Return whether the light is on."""
        return self.coordinator.data.light_level > 0

    @property
    def brightness(self) -> int:
        """Map level 0-3 onto Home Assistant's 0-255."""
        return round(self.coordinator.data.light_level * 255 / LIGHT_LEVELS)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the light on, at full level unless a brightness is given."""
        level = LIGHT_LEVELS
        if (brightness := kwargs.get(ATTR_BRIGHTNESS)) is not None:
            level = max(1, math.ceil(brightness * LIGHT_LEVELS / 255))
        await self.coordinator.async_send(CMD_LIGHT, level)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the light off."""
        await self.coordinator.async_send(CMD_LIGHT, 0)
