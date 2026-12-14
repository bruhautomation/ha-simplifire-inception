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
CONF_PUSH: Final = "instant_updates"
DEFAULT_PUSH: Final = True

DEFAULT_POWER_OFF: Final = 0
DEFAULT_POWER_LOGS: Final = 2
DEFAULT_POWER_FULL: Final = 1

DISPLAY_OFF: Final = "off"
DISPLAY_LOGS: Final = "logs_only"
DISPLAY_FULL: Final = "full_flame"
DISPLAY_MODES: Final = [DISPLAY_OFF, DISPLAY_LOGS, DISPLAY_FULL]

SCAN_INTERVAL: Final = timedelta(seconds=15)

# Thermostat limits in Celsius, from the owner's manual menu (6°C/43°F to
# 37°C/99°F). The API takes hundredths of a degree. The top is a little over
# 37 because 99 °F is 37.22 °C, and the remote works in whole °F.
MIN_SETPOINT_C: Final = 6.0
MAX_SETPOINT_C: Final = 37.25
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

# The cloud takes a few seconds to pass a command on and report the result.
# Turning the thermostat on is two writes (see climate.py); this is the pause
# between them, and how long send_command waits before reading the result.
THERMOSTAT_SECOND_WRITE_DELAY: Final = 2.0
SEND_COMMAND_SETTLE_SECONDS: Final = 8.0

# After a command, how long the fireplace may go without reporting the new
# value before a repair issue says it didn't take effect.
CONFIRM_SECONDS: Final = 45

# The fireplace may round a thermostat target (the remote works in whole °F),
# so a reported target this close, in hundredths of a °C, counts as set.
SETPOINT_TOLERANCE: Final = 100

# Instant updates: the cloud's long poll answers as soon as the fireplace's
# status changes, or with "no change" after about 57 seconds.
LONG_POLL_TIMEOUT_SECONDS: Final = 61
# Wait this long after a failed long poll, doubling up to the maximum.
PUSH_RETRY_SECONDS: Final = 30
PUSH_RETRY_MAX_SECONDS: Final = 600
# An answer this quick, this many times in a row, means the long poll isn't
# waiting for changes; pause it and leave the regular polling to do the work.
PUSH_FAST_SECONDS: Final = 0.5
PUSH_FAST_LIMIT: Final = 20
PUSH_PAUSE_SECONDS: Final = 600

# How many field changes and commands the diagnostics download keeps.
HISTORY_SIZE: Final = 100

# Poll fields left out of diagnostics and send_command results.
REDACT_FIELDS: Final = {"serial", "ipv4_address"}

# Poll fields that change on every poll and say nothing about the fireplace.
HISTORY_IGNORED_FIELDS: Final = {"timestamp"}
