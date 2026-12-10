# Changelog

All notable changes to this project are documented here, following [Keep a Changelog](https://keepachangelog.com).

## 0.1.1

### Fixed
- Display mode was backwards: choosing Full flame showed logs only and the other way round. The defaults are now 1 = Full flame and 2 = Logs only. If you saved your own values under Configure, check them.

## 0.1.0

### Added
- Control a SimpliFire Inception electric fireplace through the IntelliFire cloud: display mode (off / logs only / full flame), heater, thermostat, lights, sleep timer, room temperature and a problem sensor.
- Configurable power values for the display modes, a `send_command` service for testing unknown cloud commands, and a diagnostics download with account details and serial number removed.
