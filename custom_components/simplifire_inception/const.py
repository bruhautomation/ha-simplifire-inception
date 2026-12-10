"""Constants for the SimpliFire Inception integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "simplifire_inception"
MANUFACTURER: Final = "SimpliFire"
MODEL: Final = "Inception"

CONF_SERIAL: Final = "serial"

# The Inception reuses the IntelliFire "power" field to choose what the screen
# shows. Confirmed on a real Inception: 0 = off, 1 = full flame, 2 = logs only
# (Hearth & Home's public description had 1 and 2 the other way round). The
# mapping can still be changed in the options.
CONF_POWER_OFF: Final = "power_value_off"
CONF_POWER_LOGS: Final = "power_value_logs_only"
CONF_POWER_FULL: Final = "power_value_full_flame"

DEFAULT_POWER_OFF: Final = 0
DEFAULT_POWER_LOGS: Final = 2
DEFAULT_POWER_FULL: Final = 1

DISPLAY_OFF: Final = "off"
DISPLAY_LOGS: Final = "logs_only"
DISPLAY_FULL: Final = "full_flame"
DISPLAY_MODES: Final = [DISPLAY_OFF, DISPLAY_LOGS, DISPLAY_FULL]

SCAN_INTERVAL: Final = timedelta(seconds=15)

# Thermostat limits in Celsius, from the owner's manual menu (6°C/43°F to
# 37°C/99°F). The API takes hundredths of a degree.
MIN_SETPOINT_C: Final = 6.0
MAX_SETPOINT_C: Final = 37.0
DEFAULT_SETPOINT_C: Final = 21.0

# Sleep timer in minutes, from the owner's manual menu (15 to 120 minutes).
# The API takes seconds.
MAX_TIMER_MINUTES: Final = 120
TIMER_STEP_MINUTES: Final = 15

SERVICE_SEND_COMMAND: Final = "send_command"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
ATTR_COMMAND: Final = "command"
ATTR_VALUE: Final = "value"

# Error code 6 only says the fan starts after a short delay; it is not a fault.
INFORMATIONAL_ERROR_CODES: Final = {6}
