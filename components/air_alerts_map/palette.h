#pragma once
// The map colours of alerts.in.ua, light and dark, read from the site on 2026-12-27.
// Colour numbers are against the Tessera rule (theme roles only) and tools/check.py reports them: they are here on
// purpose, so that the tile's map looks like the site's.
#include <cstdint>

namespace esphome::air_alerts_map::palette {

struct Look {
  uint32_t calm, yellow, red, line;
  uint8_t raion_opa, oblast_opa;  // the borders, both drawn in `line`
};

constexpr Look LIGHT{0xE9DDCE, 0xFFCE34, 0xE77A6E, 0x502F01, 70, 140};
constexpr Look DARK{0x192535, 0xC8901E, 0x75202A, 0xFFFFFF, 45, 90};

}  // namespace esphome::air_alerts_map::palette
