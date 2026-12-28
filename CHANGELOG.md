# Changelog

All notable changes to this project are documented here, following [Keep a Changelog](https://keepachangelog.com).

## 0.5.0

### Removed
- The `simplifire_inception.send_command` action. It sent unverified commands to the fireplace, with values outside the range each command allows. An automation or script that calls it needs that step removed. To find which field a setting uses, change it with the remote or the IntelliFire app and read the change history in the diagnostics download.

### Security
- The sign-in forms declare the IntelliFire password as a password field, instead of plain text.

## 0.4.1

### Changed
- The integration is now marked as cloud push, since instant updates are on by default.

### Removed
- A stray test-dependency archive that had been committed to the repository. The integration itself is unchanged.

## 0.4.0

### Added
- Instant updates: changes made with the remote or the IntelliFire app show within a second or two, using the cloud's long poll. The 15-second polling carries on underneath, and the long poll retries or pauses by itself if the cloud misbehaves. It can be turned off under Configure, and diagnostics show its status.
- Icons for the fireplace, heater, display mode and timer entities.

### Changed
- Turning the Heater switch off also turns the thermostat off, so the heat stays off.
- The thermostat goes up to 99 °F (37.2 °C), the top of the remote's range; it stopped at 98.6 °F.
- A command now has 45 seconds to show in the fireplace's status before a Repairs notice, however often the status is read.

### Fixed
- `send_command` listed `timestamp` as a change every time, even when the fireplace did nothing.
- A false Repairs notice when the fireplace rounds a thermostat target (the remote works in whole °F).
- A false Repairs notice for the heater while the thermostat is deciding when it runs.
- Repairs notices stayed behind after the integration was reloaded or removed.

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
