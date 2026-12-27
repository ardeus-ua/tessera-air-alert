# Air raid map

A map of Ukraine on a tile: by raion, red for a red-level alert, yellow for yellow level (drones). In English or Russian with the screen, or in
Ukrainian by the tile's option **Language of the words**, the number of regions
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

## Privacy

The screen itself connects to nothing outside your home. The sensor script in Home Assistant asks
[siren.pp.ua](https://siren.pp.ua) for the alerts every 30 seconds and for the list of regions once a day. The service
sees your network's public IP address; nothing about your home, your entities or the region you chose is sent.

## Map data

Boundaries: OCHA's Common Operational Dataset of Ukraine,
[cod-ab-ukr on HDX](https://data.humdata.org/dataset/cod-ab-ukr), under
[CC BY-IGO](https://creativecommons.org/licenses/by/3.0/igo/), simplified for the screen.
