#pragma once
// Filling a ring row by row. Rectangles leave no seams, which triangles side by side do on the glass.
// Plain C++ with no LVGL, so it can be tried on a computer.
#include <cmath>
#include <cstdint>

namespace esphome::air_alerts_map {

constexpr int CROSSINGS = 64;

// Calls paint(x0, x1), both ends inside, for every stretch of row `y` within the ring of `count` points.
// A pixel belongs to the ring when its centre does, so two rings with a shared border never paint the same pixel
// and leave none between them. point(i, x, y) gives the i-th point in pixels.
template<typename Point, typename Paint> void row_spans(int count, int y, Point point, Paint paint) {
  float at[CROSSINGS];
  int found = 0;
  const float row = y + 0.5f;
  float px, py;
  point(count - 1, px, py);
  for (int i = 0; i < count; ++i) {
    float x, yy;
    point(i, x, yy);
    if ((py <= row) != (yy <= row) && found < CROSSINGS) {
      // Always from the upper end, so a neighbour walking the edge backwards gets the very same number.
      const bool down = py < yy;
      const float ax = down ? px : x, ay = down ? py : yy, bx = down ? x : px, by = down ? yy : py;
      const float cross = ax + (row - ay) * (bx - ax) / (by - ay);
      int k = found++;
      for (; k > 0 && at[k - 1] > cross; --k) at[k] = at[k - 1];
      at[k] = cross;
    }
    px = x;
    py = yy;
  }
  for (int k = 0; k + 1 < found; k += 2) {
    const int from = static_cast<int>(std::ceil(at[k] - 0.5f));
    const int to = static_cast<int>(std::ceil(at[k + 1] - 0.5f)) - 1;
    if (to >= from) paint(from, to);
  }
}

}  // namespace esphome::air_alerts_map
