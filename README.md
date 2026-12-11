# SimpliFire Inception for Home Assistant

A custom integration that controls a SimpliFire Inception electric fireplace through the IntelliFire cloud, the same service the IntelliFire app uses.

The built-in Home Assistant IntelliFire integration targets gas fireplaces. It can't select the Inception's third screen mode, and it labels the heater as a pilot light. This integration is built for the Inception instead, and it can be installed alongside the built-in one.

## Feature coverage

Checked against the SF-INC36 owner's manual (4200-900 Rev F, 2/24), the Inception brochure, and Hearth & Home's description of how the Inception uses the IntelliFire cloud API.

| Inception feature | In Home Assistant | Sent to the cloud as |
|---|---|---|
| Display on / off (remote power button) | Fireplace switch, Display mode select | `power` = 0 off |
| Flame on / logs only (remote flame buttons) | Display mode select: Off, Logs only, Full flame | `power` = 1 full flame, 2 logs only |
| Heater on / off | Heater switch | `pilot` = 0 / 1 |
| Thermostat, 6°C/43°F to 37°C/99°F | Thermostat (climate) | `setpoint` in hundredths of a °C, 0 = off |
| Lights: Off / Low / Medium / High | Light with three brightness levels | `light` = 0 to 3 |
| Sleep timer, 15 to 120 minutes | Sleep timer (15-minute steps), Timer remaining sensor | `time_remaining` in seconds, 0 cancels |
| Room temperature | Room temperature sensor | read from `temperature` |
| Diagnostics / faults | Problem sensor with error codes | read from `errors` |
| Background (7 choices) | **Not available yet** | no known cloud command |
| Sound effect (5 + off) and volume (low / medium / high) | **Not available yet** | no known cloud command |
| Screen brightness (low / medium / high) | **Not available yet** | no known cloud command |
| Heater enable / disable, °C / °F, Wi-Fi setup, reset | Not planned | appliance menu only |

The light and thermostat only appear if the fireplace reports having them. A "Power value" diagnostic sensor shows the raw `power` value.

### About the missing features

The owner's manual says some features "can only be accessed through the appliance menu", and Hearth & Home's description of the cloud API only covers power, heater, lights, thermostat and timer. Nobody has published cloud commands for backgrounds, sound, volume or screen brightness. To help find them:

- **Unrecognized status fields** are logged once and listed in the diagnostics download. If your Inception reports something like a background or volume field, please share the diagnostics file.
- **Advanced: `simplifire_inception.send_command`** sends any `name=value` command to the fireplace, so you can test whether a guessed command (for example `background=3`) is accepted. The cloud rejects names it doesn't know. Command names are limited to lowercase letters, numbers and underscores, and values to 0 to 10800.

### Behavior worth knowing (from the manual)

- **Heater after a power cut:** the fireplace returns to its previous state after a power cut, but the heater resets to off.
- **Heater disabled in the menu:** if the heater is disabled in the fireplace's SETTINGS menu, the Heater switch won't turn it on.
- **Temperature sensor:** room temperature comes from a sensor inside the remote and updates about every 5 minutes. The thermostat only heats when the target is above that reading.

## Install

**With HACS (recommended):**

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
- **Polling:** status is checked every 15 seconds. Changes made in Home Assistant show straight away.
- **Diagnostics:** the diagnostics download includes the raw status from the cloud, with the account details and serial number removed. Please attach it to bug reports.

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
