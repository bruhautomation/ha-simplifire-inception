# Changelog

All notable changes to this project are documented here, following [Keep a Changelog](https://keepachangelog.com).

## 0.3.0

### Added
- The thermostat shows Heating or Idle, from whether the heater is running.

### Changed
- Turning the thermostat off also turns the heater off, as the remote does.
- The change history in diagnostics leaves out `timestamp`, which changes on every poll.

### Fixed
- The Heater switch now works. It sent `pilot`, which the Inception ignores; the remote's heat button uses `height`, found from an owner's change history. The switch also shows on while the thermostat is heating.

## 0.2.0

### Added
- The diagnostics download keeps a history of every status field the fireplace changed and every command sent (the last 100), so changing a setting with the remote or the IntelliFire app shows which field it uses.
- A notice under Settings > Repairs when the fireplace doesn't report a command's result within about 45 seconds, with heater-specific checks (heater enabled in SETTINGS, the 3-hour and overheat cutoffs). It clears itself once the fireplace reports the change.
- The `send_command` action now waits for the fireplace, re-reads its status and returns the fields that changed.
- Install steps for the Marketplace in Home Assistant 2026.11 and newer.

### Changed
- Turning the thermostat on writes the target twice. On the Inception the first write only turns thermostat mode on and keeps the old target.

### Fixed
- Room temperature showed 32 °F (0 °C) when the remote had no reading. It now shows as unknown.

## 0.1.1

### Fixed
- Display mode was backwards: choosing Full flame showed logs only and the other way round. The defaults are now 1 = Full flame and 2 = Logs only. If you saved your own values under Configure, check them.

## 0.1.0

### Added
- Control a SimpliFire Inception electric fireplace through the IntelliFire cloud: display mode (off / logs only / full flame), heater, thermostat, lights, sleep timer, room temperature and a problem sensor.
- Configurable power values for the display modes, a `send_command` service for testing unknown cloud commands, and a diagnostics download with account details and serial number removed.
