# Changelog

## 0.4.1

- The map is drawn in the screen's own colours again, as Tessera's rules ask: the colours of alerts.in.ua of 0.4.0 are
  gone.
- The plugins page says that the data comes from a service outside the home.
- Build the screen again. The sensor script stays as it is.

## 0.4.0

- The map uses the colours of alerts.in.ua, in the light and the dark look: beige or navy for calm raions, the site's
  yellow and red, thin borders.
- Build the screen again. The sensor script stays as it is.

## 0.3.0 - 2026-12-27
- No more fine lines inside the coloured raions, and the calm raions show their borders.
- Russian, and Ukrainian as a choice of the tile (Language of the words).
- Build the screen again. The sensor script stays as it is.

## 0.2.0 - 2026-12-27
- The map shows raions: only the part of an oblast under alert is coloured.
- Build the screen again, then copy the new `home_assistant/air_alerts.py` to `/config/air_alerts.py`.

## 0.1.1 - 2026-12-27
- The colour follows the threat level: yellow for drones, red for a red-level alert.
- A community alert that has not changed for a day is no longer drawn.
- Copy the new `home_assistant/air_alerts.py` to `/config/air_alerts.py`.

## 0.1.0 - 2026-12-27
- First version: the map, the number of regions under alert and your region.
