#include "air_alerts_map.h"
#include "geometry.h"
#include "spans.h"
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>

namespace esphome::air_alerts_map {

using tessera::Font;
using tessera::Tone;
namespace ui = tessera::ui;

// The tile: the map of Ukraine drawn from geometry.h, the number of regions under alert and the chosen region.
// The state of the entity is the string of home_assistant/air_alerts.py: a level for every raion (0 none, 1 yellow,
// 2 red), three to a character. The older string of 27 letters, one per oblast (A red, P yellow, N none), is read too.
class MapTile : public tessera::Tile {
 public:
  explicit MapTile(const tessera::Plugin *plugin) : plugin_(plugin) {}

  void create(const tessera::TileContext &c) override {
    width_ = c.width;
    height_ = c.height;
    home_ = atoi(c.options["region"] | "9");
    if (home_ < 0 || home_ >= REGIONS) home_ = 9;

    ukrainian_ = strcmp(c.options["language"] | "auto", "uk") == 0;
    compact_ = c.columns < 2 && c.rows < 2;
    const int title_h = ui::line_height(compact_ ? Font::VALUE : Font::TITLE);
    const int line_h = ui::line_height(Font::BODY);
    title_ = ui::label(c.parent, compact_ ? Font::VALUE : Font::TITLE, theme::INK);
    lv_obj_set_width(title_, width_);
    home_line_ = ui::label(c.parent, Font::BODY, theme::MUTED);
    lv_obj_set_width(home_line_, width_);

    if (compact_) {
      lv_obj_set_style_text_align(title_, LV_TEXT_ALIGN_CENTER, 0);
      lv_obj_set_style_text_align(home_line_, LV_TEXT_ALIGN_CENTER, 0);
      const int top = (height_ - title_h - line_h) / 2;
      lv_obj_set_pos(title_, 0, top);
      lv_obj_set_pos(home_line_, 0, top + title_h);
      return;
    }
    lv_obj_set_pos(title_, 0, 0);
    lv_obj_set_pos(home_line_, 0, height_ - line_h);

    // The largest map with Ukraine's shape that fits between the two lines.
    const int room = height_ - title_h - line_h - 2 * ui::px(4);
    int w = width_, h = static_cast<int>(static_cast<int64_t>(w) * MAP_H / MAP_W);
    if (h > room) {
      h = room;
      w = static_cast<int>(static_cast<int64_t>(h) * MAP_W / MAP_H);
    }
    if (w <= 0 || h <= 0) return;
    map_ = lv_obj_create(c.parent);
    lv_obj_remove_style_all(map_);
    // The map only draws: a tap goes to the tile.
    lv_obj_remove_flag(map_, static_cast<lv_obj_flag_t>(LV_OBJ_FLAG_CLICKABLE | LV_OBJ_FLAG_SCROLLABLE));
    lv_obj_set_size(map_, w, h);
    lv_obj_set_pos(map_, (width_ - w) / 2, title_h + ui::px(4) + (room - h) / 2);
    lv_obj_add_event_cb(map_, &MapTile::draw_, LV_EVENT_DRAW_MAIN, this);
  }

  void on_state(JsonObjectConst data) override {
    uint8_t next[RAIONS] = {0};
    const bool ok = read_(data["state"] | "", next);
    if (!ok) memset(next, 0, sizeof(next));
    chosen_ = !data["state"].isNull();
    const bool changed = memcmp(next, levels_, sizeof(levels_)) != 0;
    memcpy(levels_, next, sizeof(levels_));
    known_ = ok;
    if (changed && map_) lv_obj_invalidate(map_);
  }

  void on_tick(uint32_t) override {
    int count = 0;
    for (int i = 0; known_ && i < REGIONS; ++i) count += level_(i) > 0;
    const Tone tone = !known_ ? Tone::NORMAL : count ? Tone::ALERT : Tone::GOOD;

    std::string title, line;
    if (!known_) {
      // Never a calm map without data: say so.
      title = word_(chosen_ ? "no_data" : "choose");
    } else {
      title = compact_ ? std::to_string(count)
                       : count ? tessera::format(word_("count"), count) : std::string(word_("calm"));
      const int status = level_(home_);
      const char *said = word_(status == 2 ? "alert" : status == 1 ? "partial" : "clear");
      line = compact_ ? std::string(said) : std::string(word_("r" + std::to_string(home_))) + ": " + said;
    }
    if (compact_) ui::set_font(title_, known_ ? Font::VALUE : Font::BODY);
    ui::set_text(title_, title);
    ui::set_text(home_line_, line);
    ui::set_tone(title_, tone, theme::INK);
    const int mine = known_ ? level_(home_) : 0;
    ui::set_tone(home_line_, mine == 2 ? Tone::ALERT : mine == 1 ? Tone::BUSY : Tone::NORMAL, theme::MUTED);
  }

  void on_theme() override {
    on_tick(0);
    if (map_) lv_obj_invalidate(map_);
  }

 private:
  // A word in the tile's language: the screen's own, or Ukrainian under its own keys.
  const char *word_(const std::string &key) const { return plugin_->text(ukrainian_ ? ("uk_" + key).c_str() : key.c_str()); }

  static bool read_(const char *state, uint8_t *out) {
    const size_t length = strlen(state);
    if (length == REGIONS) {
      for (int i = 0; i < RAIONS; ++i) {
        const char s = state[RAION_REGION[i]];
        if (s != 'A' && s != 'P' && s != 'N') return false;
        out[i] = s == 'A' ? 2 : s == 'P' ? 1 : 0;
      }
      return true;
    }
    if (length != (RAIONS + 2) / 3) return false;
    static const char ALPHABET[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    for (size_t c = 0; c < length; ++c) {
      const char *at = strchr(ALPHABET, state[c]);
      if (at == nullptr) return false;
      const int bits = static_cast<int>(at - ALPHABET);
      for (int k = 0; k < 3 && c * 3 + k < RAIONS; ++k) {
        const int level = (bits >> (2 * k)) & 3;
        if (level > 2) return false;
        out[c * 3 + k] = level;
      }
    }
    return true;
  }

  // The highest level of an oblast's raions.
  int level_(int region) const {
    int level = 0;
    for (int i = 0; i < RAIONS; ++i)
      if (RAION_REGION[i] == region && levels_[i] > level) level = levels_[i];
    return level;
  }

  lv_color_t fill_(int raion) const {
    if (levels_[raion] == 2) return ui::tone_color(Tone::ALERT, theme::INK);
    if (levels_[raion] == 1) return ui::tone_color(Tone::BUSY, theme::INK);
    // Calm: a shade off the card, so the raion shows on it in both looks.
    return lv_color_mix(ui::color(theme::INK), ui::color(theme::TRACK), 22);
  }

  static void draw_(lv_event_t *e) {
    auto *self = static_cast<MapTile *>(lv_event_get_user_data(e));
    auto *obj = static_cast<lv_obj_t *>(lv_event_get_target(e));
    lv_layer_t *layer = lv_event_get_layer(e);
    lv_area_t a;
    lv_obj_get_coords(obj, &a);
    const int w = lv_area_get_width(&a);
    // Geometry is in MAP_W units across; the same scale both ways keeps the shape.
    auto px = [&](uint16_t i) { return a.x1 + static_cast<int>(static_cast<int64_t>(POINTS[i][0]) * (w - 1) / MAP_W); };
    auto py = [&](uint16_t i) { return a.y1 + static_cast<int>(static_cast<int64_t>(POINTS[i][1]) * (w - 1) / MAP_W); };
    // The screen redraws in bands: what lies outside this one makes no draw task.
    const lv_area_t clip = layer->_clip_area;
    auto inside = [&](const lv_draw_line_dsc_t &line) {
      const auto top = line.p1.y < line.p2.y ? line.p1.y : line.p2.y;
      const auto bottom = line.p1.y < line.p2.y ? line.p2.y : line.p1.y;
      return bottom + line.width >= clip.y1 && top - line.width <= clip.y2;
    };
    auto outline = [&](uint16_t first, uint16_t count, lv_draw_line_dsc_t &line) {
      for (int i = 0; i < count; ++i) {
        const uint16_t from = first + i, to = first + (i + 1) % count;
        line.p1.x = px(from);
        line.p1.y = py(from);
        line.p2.x = px(to);
        line.p2.y = py(to);
        if (inside(line)) lv_draw_line(layer, &line);
      }
    };

    // The raions, large to small, row by row.
    lv_draw_rect_dsc_t fill;
    lv_draw_rect_dsc_init(&fill);
    for (const Ring &ring : RINGS) {
      fill.bg_color = self->fill_(ring.raion);
      int top = INT32_MAX, bottom = INT32_MIN;
      for (int i = 0; i < ring.count; ++i) {
        const int y = py(ring.first + i);
        top = y < top ? y : top;
        bottom = y > bottom ? y : bottom;
      }
      top = top < clip.y1 ? clip.y1 : top;
      bottom = bottom > clip.y2 ? clip.y2 : bottom;
      for (int y = top; y <= bottom; ++y) {
        row_spans(
            ring.count, y,
            [&](int i, float &x, float &yy) {
              x = static_cast<float>(px(ring.first + i));
              yy = static_cast<float>(py(ring.first + i));
            },
            [&](int from, int to) {
              const lv_area_t stretch = {from, y, to, y};
              lv_draw_rect(layer, &fill, &stretch);
            });
      }
    }
    // Borders after every fill: quiet ones between calm raions first, light ones around the coloured over them.
    lv_draw_line_dsc_t thin;
    lv_draw_line_dsc_init(&thin);
    thin.width = ui::px(1);
    for (int alerted = 0; alerted < 2; ++alerted) {
      thin.color = ui::color(alerted ? theme::CARD : theme::MUTED);
      thin.opa = alerted ? LV_OPA_COVER : LV_OPA_50;
      for (const Ring &ring : RINGS)
        if ((self->levels_[ring.raion] > 0) == (alerted == 1)) outline(ring.first, ring.count, thin);
    }
    // The oblasts over them, then the chosen one over its neighbours.
    lv_draw_line_dsc_t edge;
    lv_draw_line_dsc_init(&edge);
    edge.color = ui::color(theme::MUTED);
    edge.width = ui::px(1);
    auto side = [&](const Border &border) {
      edge.p1.x = px(border.from);
      edge.p1.y = py(border.from);
      edge.p2.x = px(border.to);
      edge.p2.y = py(border.to);
      if (inside(edge)) lv_draw_line(layer, &edge);
    };
    for (const Border &border : BORDERS) side(border);
    edge.color = ui::color(theme::INK);
    edge.width = ui::px(2);
    edge.round_start = edge.round_end = 1;
    for (const Border &border : BORDERS)
      if (border.region == self->home_ || border.other == self->home_) side(border);
  }

  const tessera::Plugin *plugin_;
  int width_ = 0, height_ = 0, home_ = 9;
  bool compact_ = false, known_ = false, chosen_ = false, ukrainian_ = false;
  uint8_t levels_[RAIONS] = {0};
  lv_obj_t *title_{}, *home_line_{}, *map_{};
};

void AirAlertsMap::setup() {
  add_tile("map", [this]() { return new MapTile(this); });
}

}  // namespace esphome::air_alerts_map
