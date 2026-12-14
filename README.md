# SimpliFire Inception for Home Assistant

A custom integration that controls a SimpliFire Inception electric fireplace through the IntelliFire cloud, the same service the IntelliFire app uses.

The built-in Home Assistant IntelliFire integration targets gas fireplaces. It can't select the Inception's third screen mode, and it labels the heater as a pilot light. This integration is built for the Inception instead, and it can be installed alongside the built-in one.

## Feature coverage

Checked against the SF-INC36 owner's and service manuals, the Inception brochure, Hearth & Home's description of how the Inception uses the IntelliFire cloud API, and what Inception owners have reported.

| Inception feature | In Home Assistant | Sent to the cloud as |
|---|---|---|
| Display on / off (remote power button) | Fireplace switch, Display mode select | `power` = 0 off |
| Flame on / logs only (remote flame buttons) | Display mode select: Off, Logs only, Full flame | `power` = 1 full flame, 2 logs only |
| Heater on / off (remote heat button) | Heater switch, also on while the thermostat heats | `height` = 0 / 1 |
| Thermostat, 6°C/43°F to 37°C/99°F | Thermostat (climate), shows Heating or Idle | `setpoint` in hundredths of a °C, 0 = off; turning on writes it twice; off also sends `height` = 0 |
| Lights: Off / Low / Medium / High | Light with three brightness levels | `light` = 0 to 3 |
| Sleep timer, 15 to 120 minutes | Sleep timer (15-minute steps), Timer remaining sensor | `time_remaining` in seconds, 0 cancels |
| Room temperature | Room temperature sensor (only while the thermostat is on) | read from `temperature`, whole °C |
| Diagnostics / faults | Problem sensor with error codes | read from `errors` |
| Background (7 choices) | **Not available** | not in the cloud's status, no known command |
| Sound effect (5 + off) and volume (low / medium / high) | **Not available** | not in the cloud's status, no known command |
| Screen brightness (low / medium / high) | **Not available** | not in the cloud's status, no known command |
| Heater enable / disable, °C / °F, Wi-Fi setup, reset | Not planned | appliance menu only |

The light and thermostat only appear if the fireplace reports having them. A "Power value" diagnostic sensor shows the raw `power` value.

### About the missing features

The owner's manual says some features "can only be accessed through the appliance menu", and Hearth & Home's description of the cloud API only covers power, heater, lights, thermostat and timer. A real Inception's full status (firmware 1.0.1) has no field for backgrounds, sound, volume or screen brightness, so the cloud most likely can't see or set them, and nobody has published commands for them. If your fireplace or a later firmware differs, these will show it:

- **Unrecognized status fields** are logged once and listed in the diagnostics download. If your Inception reports something like a background or volume field, please share the diagnostics file.
- **Change history:** the diagnostics download lists every status field the fireplace changed, and every command Home Assistant sent, since Home Assistant started (the last 100). Change a setting with the remote or the IntelliFire app, then download diagnostics: the history shows which field it changed.
- **Advanced: `simplifire_inception.send_command`** sends any `name=value` command to the fireplace, so you can test whether a guessed command (for example `background=3`) works. It waits about 8 seconds, re-reads the status and returns the fields that changed (run it from **Developer tools > Actions** to see the result). The cloud rejects names it doesn't know. An empty `changed` list means nothing happened. A changed field is not proof either: the cloud stores some values the Inception then ignores (`pilot` is one), so check the fireplace itself. Command names are limited to lowercase letters, numbers and underscores, and values to 0 to 10800.

### Behavior worth knowing (from the manual)

- **Heater after a power cut:** the fireplace returns to its previous state after a power cut, but the heater resets to off.
- **Heater disabled in the menu:** if the heater is disabled in the fireplace's SETTINGS menu, the Heater switch won't turn it on.
- **Heater cutoffs:** the heater turns itself off after 3 hours of continuous use, and after overheating. Turn the heater or thermostat on again to resume.
- **Temperature sensor:** room temperature comes from a sensor inside the remote and updates about every 5 minutes. The thermostat only heats when the target is above that reading. The Inception only reports it while the thermostat is on; the rest of the time it sends 0, which shows as unknown.
- **Thermostat on:** writing a target while the thermostat is off only turns the thermostat on and keeps the old target, so the integration writes it a second time to set it. Writing 0 turns the thermostat off.

### Heater

The Inception has two ways to heat, and both show in Home Assistant:

- **Heater switch:** the remote's heat button. The heater runs at full power until it's turned off (or its 3-hour cutoff). Sent to the cloud as `height` = 1 / 0. Turning it off also turns the thermostat off, because a thermostat left on would start the heater again.
- **Thermostat:** heats until the room reaches the target, then waits. The thermostat shows **Heating** while the heater runs and **Idle** while it waits, and the Heater switch shows on while it heats. Turning the thermostat off also turns the heater off, as the remote does.

Hearth & Home's public description said the heater was `pilot` and that `height` was unused. An owner's change history showed the opposite: the remote's heat button and the thermostat both change `height`, and the fireplace ignores `pilot`.

If the cloud reports the heater in a different state 45 seconds after a command, a notice appears under **Settings > Repairs**, and the switch goes back to what the fireplace reports. If that happens, check the heater is enabled in the fireplace's SETTINGS menu, then download diagnostics from the device page and attach them to a [GitHub issue](https://github.com/bruhautomation/ha-simplifire-inception/issues).

## Install

**Home Assistant 2026.11 and newer:** HACS is built in as the Marketplace. Go to **Settings > Marketplace**, choose **Add from link**, and enter `https://github.com/bruhautomation/ha-simplifire-inception` (adding a custom repository needs a connected GitHub account). Install **SimpliFire Inception** and restart Home Assistant.

**Older versions, with HACS:**

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bruhautomation&repository=ha-simplifire-inception&category=integration)

Or in HACS, open the menu, choose **Custom repositories**, and add `https://github.com/bruhautomation/ha-simplifire-inception` with the type **Integration**. Then install **SimpliFire Inception** and restart Home Assistant.

**By hand:** copy `custom_components/simplifire_inception` into your Home Assistant `config/custom_components/` folder, then restart.

**Then set it up:**

[![Open your Home Assistant instance and start setting up SimpliFire Inception.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=simplifire_inception)

Or go to **Settings > Devices & services > Add integration > SimpliFire Inception**. Sign in with your IntelliFire app email and password. If the account has more than one fireplace, pick the Inception.

Requires Home Assistant 2025.2 or newer. The integration icon shows from Home Assistant 2026.3.

## Display mode values

The Inception's screen modes are power values **0 = Off, 1 = Full flame, 2 = Logs only**, confirmed on a real fireplace. (Hearth & Home's public description listed 1 and 2 the other way round, and version 0.1.0 followed it.) If Home Assistant ever shows the wrong mode:

1. Open the fireplace's device page and find the **Power value** sensor.
2. Switch between each mode in the IntelliFire app and note the value for each one.
3. If they differ from the defaults, open the integration's **Configure** dialog and enter the right values.

## Notes

- **Cloud only:** this uses the unofficial IntelliFire cloud API (`iftapi.net`), so it needs internet access and may break if Hearth & Home change it.
- **Instant updates:** Home Assistant keeps a connection to the IntelliFire cloud open (the cloud's "long poll", which the app uses too), so a change made with the remote or the app shows within a second or two. Status is also checked every 15 seconds, so nothing is lost if that connection drops; it retries by itself. To turn it off, open the integration's **Configure** dialog. The diagnostics download shows whether it is listening.
- **Checking commands:** changes made in Home Assistant show straight away. If the cloud reports a different value 45 seconds later, a notice appears under **Settings > Repairs**. This catches a fireplace that is offline or refuses a change; it can't catch a value the cloud stores but the fireplace ignores.
- **Diagnostics:** the diagnostics download includes the raw status from the cloud and the recent change history, with the account details, serial number and IP address removed. Please attach it to bug reports.

## Releasing

Releases are automatic:

1. In a pull request, bump `version` in `custom_components/simplifire_inception/manifest.json` and add a matching `## x.y.z` section to `CHANGELOG.md`. A check fails the pull request if the section is missing.
2. Merge it. The **Release** workflow tags `vx.y.z` on `main` and publishes a GitHub release with that changelog section as the notes.

## Development

```
pip install -r requirements_test.txt
python -m pytest
```

Tests run in CI on every push and pull request, along with HACS and hassfest validation. See [CHANGELOG.md](CHANGELOG.md) for release notes.

Not affiliated with SimpliFire, IntelliFire or Hearth & Home Technologies.
