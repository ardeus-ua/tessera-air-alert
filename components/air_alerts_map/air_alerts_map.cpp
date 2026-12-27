#include "air_alerts_map.h"
#include "geometry.h"
#include <cstdlib>
#include <cstring>
#include <string>

namespace esphome::air_alerts_map {

using tessera::Font;
using tessera::Tone;
namespace ui = tessera::ui;

// The tile: the map of Ukraine drawn from geometry.h, the number of regions under alert and the chosen region.
// The state of the entity is the string of home_assistant/air_alerts.py, one letter per region: A red level, P yellow level, N none.
class MapTile : public tessera::Tile {
 public:
  explicit MapTile(const tessera::Plugin *plugin) : plugin_(plugin) {}

  void create(const tessera::TileContext &c) override {
    width_ = c.width;
    height_ = c.height;
    home_ = atoi(c.options["region"] | "9");
    if (home_ < 0 || home_ >= REGIONS) home_ = 9;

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
    const char *state = data["state"] | "";
    char next[REGIONS + 1] = {0};
    bool ok = strlen(state) == REGIONS;
    for (int i = 0; ok && i < REGIONS; ++i) {
      ok = state[i] == 'A' || state[i] == 'P' || state[i] == 'N';
      next[i] = state[i];
    }
    if (!ok) memset(next, 0, sizeof(next));
    chosen_ = !data["state"].isNull();
    const bool changed = memcmp(next, states_, sizeof(states_)) != 0;
    memcpy(states_, next, sizeof(states_));
    known_ = ok;
    if (changed && map_) lv_obj_invalidate(map_);
  }

  void on_tick(uint32_t) override {
    int count = 0;
    for (int i = 0; known_ && i < REGIONS; ++i) count += states_[i] != 'N';
    const Tone tone = !known_ ? Tone::NORMAL : count ? Tone::ALERT : Tone::GOOD;

    std::string title, line;
    if (!known_) {
      // Never a calm map without data: say so.
      title = plugin_->text(chosen_ ? "no_data" : "choose");
    } else {
      title = compact_ ? std::to_string(count)
                       : count ? tessera::format(plugin_->text("count"), count) : std::string(plugin_->text("calm"));
      const std::string key = "r" + std::to_string(home_);
      const char status = states_[home_];
      line = std::string(plugin_->text(key.c_str())) + ": " +
             plugin_->text(status == 'A' ? "alert" : status == 'P' ? "partial" : "clear");
      if (compact_) line = plugin_->text(status == 'A' ? "alert" : status == 'P' ? "partial" : "clear");
    }
    if (compact_) ui::set_font(title_, known_ ? Font::VALUE : Font::BODY);
    ui::set_text(title_, title);
    ui::set_text(home_line_, line);
    ui::set_tone(title_, tone, theme::INK);
    const char mine = known_ ? states_[home_] : 'N';
    ui::set_tone(home_line_, mine == 'A' ? Tone::ALERT : mine == 'P' ? Tone::BUSY : Tone::NORMAL, theme::MUTED);
  }

  void on_theme() override {
    on_tick(0);
    if (map_) lv_obj_invalidate(map_);
  }

 private:
  lv_color_t fill_(int region) const {
    const char s = states_[region];
    if (s == 'A') return ui::tone_color(Tone::ALERT, theme::INK);
    if (s == 'P') return ui::tone_color(Tone::BUSY, theme::INK);
    return ui::color(theme::TRACK);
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

    // Rings are ordered large to small, so Kyiv city lies over Kyiv oblast.
    for (const Ring &ring : RINGS) {
      lv_draw_triangle_dsc_t fill;
      lv_draw_triangle_dsc_init(&fill);
      fill.color = self->fill_(ring.region);
      for (int t = ring.tri_first; t < ring.tri_first + ring.tri_count; ++t) {
        for (int k = 0; k < 3; ++k) {
          fill.p[k].x = px(TRIANGLES[t][k]);
          fill.p[k].y = py(TRIANGLES[t][k]);
        }
        lv_draw_triangle(layer, &fill);
      }
      lv_draw_line_dsc_t line;
      lv_draw_line_dsc_init(&line);
      line.color = ui::color(theme::CARD);
      line.width = 1;
      for (int i = 0; i < ring.count; ++i) {
        const uint16_t from = ring.first + i, to = ring.first + (i + 1) % ring.count;
        line.p1.x = px(from);
        line.p1.y = py(from);
        line.p2.x = px(to);
        line.p2.y = py(to);
        lv_draw_line(layer, &line);
      }
    }
    // The chosen region's outline last, over its neighbours.
    lv_draw_line_dsc_t mark;
    lv_draw_line_dsc_init(&mark);
    mark.color = ui::color(theme::INK);
    mark.width = 2;
    mark.round_start = mark.round_end = 1;
    for (const Ring &ring : RINGS) {
      if (ring.region != self->home_) continue;
      for (int i = 0; i < ring.count; ++i) {
        const uint16_t from = ring.first + i, to = ring.first + (i + 1) % ring.count;
        mark.p1.x = px(from);
        mark.p1.y = py(from);
        mark.p2.x = px(to);
        mark.p2.y = py(to);
        lv_draw_line(layer, &mark);
      }
    }
  }

  const tessera::Plugin *plugin_;
  int width_ = 0, height_ = 0, home_ = 9;
  bool compact_ = false, known_ = false, chosen_ = false;
  char states_[REGIONS + 1] = {0};
  lv_obj_t *title_{}, *home_line_{}, *map_{};
};

void AirAlertsMap::setup() {
  add_tile("map", [this]() { return new MapTile(this); });
}

}  // namespace esphome::air_alerts_map
