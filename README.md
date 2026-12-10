# SimpliFire Inception for Home Assistant

A custom integration that controls a SimpliFire Inception electric fireplace through the IntelliFire cloud, the same service the IntelliFire app uses.

The built-in Home Assistant IntelliFire integration targets gas fireplaces. It can't select the Inception's third screen mode, and it labels the heater as a pilot light. This integration is built for the Inception instead, and it can be installed alongside the built-in one.

## What you get

| Entity | What it does | Sent to the cloud as |
|---|---|---|
| Fireplace (switch) | Flame display on (full flame) or off | `power` |
| Display mode (select) | Off, Logs only, Full flame | `power` = 0 / 1 / 2 |
| Heater (switch) | Heater on or off | `pilot` |
| Thermostat (climate) | Off or heat to a target temperature | `setpoint` (hundredths of a °C, 0 = off) |
| Light | Three brightness levels | `light` = 0 to 3 |
| Sleep timer (number) | Minutes until it turns off, 0 cancels | `time_remaining` (seconds) |
| Room temperature, Timer remaining (sensors) | Readings from the fireplace | |
| Problem (binary sensor) | On when the fireplace reports an error code | |
| Power value (diagnostic sensor) | The raw `power` value, for checking the display mode mapping | |

The light and thermostat only appear if the fireplace reports having them.

## Install

**With HACS:** add this repository as a custom repository (category: Integration), install "SimpliFire Inception", then restart Home Assistant.

**By hand:** copy `custom_components/simplifire_inception` into your Home Assistant `config/custom_components/` folder, then restart.

Then go to **Settings > Devices & services > Add integration > SimpliFire Inception** and sign in with your IntelliFire app email and password. If the account has more than one fireplace, you'll be asked to pick the Inception.

## Checking the display mode mapping

Hearth & Home described the Inception's screen modes as power values 0, 1 and 2, but the public description was ambiguous. The defaults are **0 = Off, 1 = Logs only, 2 = Full flame**. To confirm them:

1. Open the fireplace's device page and find the **Power value** sensor.
2. Switch between each mode in the IntelliFire app and note the value for each one.
3. If they differ from the defaults, open the integration's **Configure** dialog and enter the right values.

## Notes

- **Cloud only:** this uses the unofficial IntelliFire cloud API (`iftapi.net`), so it needs internet access and may break if Hearth & Home change it.
- **Polling:** status is checked every 15 seconds. Changes made in Home Assistant show straight away.
- **Heater and thermostat:** how the Inception's heater switch and thermostat interact hasn't been confirmed on a real unit yet.
- **Diagnostics:** the diagnostics download includes the raw status from the cloud, with the account details and serial number removed. Please attach it to bug reports.

## Development

```
pip install pytest-homeassistant-custom-component aioresponses
pytest
```

Not affiliated with SimpliFire, IntelliFire or Hearth & Home Technologies.
