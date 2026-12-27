# Air raid map

A map of Ukraine on a tile: red for an oblast with a red-level alert anywhere in it, yellow for yellow level only (drones), the number of regions
under alert above it and your own region below it. Data: [siren.pp.ua](https://siren.pp.ua), no token needed.

> Not a warning system. Data can be late or missing: always follow the sirens and official alerts.

## Set up

1. Copy `home_assistant/air_alerts.py` from this plugin's folder to `/config/air_alerts.py` in Home Assistant.
2. In `configuration.yaml` add the sensor below, then restart Home Assistant.

   ```yaml
   command_line:
     - sensor:
         name: Air alerts map
         unique_id: air_alerts_map
         command: "python3 /config/air_alerts.py"
         scan_interval: 30
         command_timeout: 30
   ```

3. In the Tessera app add the plugin to your screen and apply.
4. Place **Alert map** in Layout, choose `sensor.air_alerts_map` and your region.

## Map data

Boundaries: [geoBoundaries](https://www.geoboundaries.org) UKR ADM1, from OpenStreetMap, under the
[Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). © OpenStreetMap contributors.
