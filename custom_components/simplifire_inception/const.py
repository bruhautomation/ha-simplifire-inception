"""Constants for the SimpliFire Inception integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "simplifire_inception"
MANUFACTURER: Final = "SimpliFire"
MODEL: Final = "Inception"

CONF_SERIAL: Final = "serial"

# The Inception reuses the IntelliFire "power" field to choose what the screen
# shows. Hearth & Home described the values as 0, 1 and 2, but the public
# description was ambiguous, so the mapping can be changed in the options.
CONF_POWER_OFF: Final = "power_value_off"
CONF_POWER_LOGS: Final = "power_value_logs_only"
CONF_POWER_FULL: Final = "power_value_full_flame"

DEFAULT_POWER_OFF: Final = 0
DEFAULT_POWER_LOGS: Final = 1
DEFAULT_POWER_FULL: Final = 2

DISPLAY_OFF: Final = "off"
DISPLAY_LOGS: Final = "logs_only"
DISPLAY_FULL: Final = "full_flame"
DISPLAY_MODES: Final = [DISPLAY_OFF, DISPLAY_LOGS, DISPLAY_FULL]

SCAN_INTERVAL: Final = timedelta(seconds=15)

# Thermostat limits in Celsius (the API takes hundredths of a degree).
MIN_SETPOINT_C: Final = 5.0
MAX_SETPOINT_C: Final = 37.0
DEFAULT_SETPOINT_C: Final = 21.0

# Sleep timer limit in minutes (the API takes seconds, up to 10800).
MAX_TIMER_MINUTES: Final = 180

# Error code 6 only says the fan starts after a short delay; it is not a fault.
INFORMATIONAL_ERROR_CODES: Final = {6}
