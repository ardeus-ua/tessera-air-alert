#!/usr/bin/env python3
"""geometry.h from a GeoJSON of Ukraine's oblasts (geoBoundaries UKR ADM1, ODbL).

    python3 make_geometry.py boundaries.geojson geometry.h
"""
import json
import math
import sys

# ISO 3166-2 codes in the order of the letters of the sensor (air_alerts_map/home_assistant/air_alerts.py).
ORDER = [43, 7, 5, 12, 14, 18, 21, 23, 26, 30, 32, 35, 9, 46, 48, 51, 53, 56, 40, 59, 61, 63, 65, 68, 71, 77, 74]
WIDTH = 10000
TOLERANCE = 22      # in map units: about half a pixel on a map 800 px wide, doubled
MIN_AREA = 1500     # smaller islands are left out, unless it is all a region has


def area(ring):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2


def simplify(points, tolerance):
    """Douglas-Peucker on an open line."""
    if len(points) < 3:
        return points
    (ax, ay), (bx, by) = points[0], points[-1]
    length = math.hypot(bx - ax, by - ay)
    best, at = 0, 0
    for i in range(1, len(points) - 1):
        x, y = points[i]
        d = abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / length if length else math.hypot(x - ax, y - ay)
        if d > best:
            best, at = d, i
    if best <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[:at + 1], tolerance)[:-1] + simplify(points[at:], tolerance)


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def triangulate(ring):
    """Ear clipping of a simple polygon with positive area: triples of indices."""
    left = list(range(len(ring)))
    out = []
    while len(left) > 3:
        for k in range(len(left)):
            i, j, l = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, b, c = ring[i], ring[j], ring[l]
            if cross(a, b, c) <= 0:
                continue
            if any(ring[p] not in (a, b, c) and cross(a, b, ring[p]) >= 0 and cross(b, c, ring[p]) >= 0
                   and cross(c, a, ring[p]) >= 0 for p in left):
                continue
            out.append((i, j, l))
            del left[k]
            break
        else:
            raise ValueError('cannot triangulate: the simplified outline crosses itself')
    out.append(tuple(left))
    return out


def shape(ring, tolerance):
    """Simplify a closed ring and triangulate it; a finer tolerance when the coarse one folds it over."""
    far = max(range(len(ring)), key=lambda i: math.dist(ring[0], ring[i]))
    for t in (tolerance, tolerance / 2, tolerance / 4, 0):
        out = simplify(ring[:far + 1], t)[:-1] + simplify(ring[far:] + ring[:1], t)[:-1]
        out = [p for i, p in enumerate(out) if p != out[i - 1]]
        if len(out) < 3:
            continue
        if area(out) < 0:
            out = out[::-1]
        try:
            return out, triangulate(out)
        except ValueError:
            continue
    raise ValueError('cannot triangulate a ring')


def main(source, target):
    with open(source, encoding='utf-8') as f:
        features = json.load(f)['features']
    by_iso = {f['properties']['shapeISO']: f['geometry'] for f in features}
    missing = [f'UA-{n:02}' for n in ORDER if f'UA-{n:02}' not in by_iso]
    if missing:
        raise SystemExit(f'missing {missing}; found {sorted(by_iso)}')

    squeeze = math.cos(math.radians(48.4))
    regions = []
    for n in ORDER:
        g = by_iso[f'UA-{n:02}']
        polygons = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        regions.append([[(lon * squeeze, -lat) for lon, lat, *_ in p[0][:-1]] for p in polygons])

    every = [p for r in regions for ring in r for p in ring]
    x0, y0 = min(p[0] for p in every), min(p[1] for p in every)
    scale = WIDTH / (max(p[0] for p in every) - x0)
    height = math.ceil((max(p[1] for p in every) - y0) * scale)

    rings = []
    for index, region in enumerate(regions):
        scaled = [[(round((x - x0) * scale), round((y - y0) * scale)) for x, y in ring] for ring in region]
        scaled = [[p for i, p in enumerate(r) if p != r[i - 1]] for r in scaled]
        biggest = max(scaled, key=lambda r: abs(area(r)))
        for ring in scaled:
            if ring is biggest or abs(area(ring)) >= MIN_AREA:
                out, tris = shape(ring, TOLERANCE)
                rings.append((index, out, tris))
    rings.sort(key=lambda r: -abs(area(r[1])))

    points, triangles, rows = [], [], []
    for index, ring, tris in rings:
        first, tri_first = len(points), len(triangles)
        points += ring
        triangles += [tuple(first + i for i in t) for t in tris]
        rows.append((index, first, len(ring), tri_first, len(tris)))

    lines = ['#pragma once', '// Made by tools/make_geometry.py from geoBoundaries UKR ADM1 (OpenStreetMap, ODbL 1.0).',
             '#include <cstdint>', '', 'namespace esphome::air_alerts_map {', '',
             f'constexpr int REGIONS = {len(ORDER)};', f'constexpr int MAP_W = {WIDTH};',
             f'constexpr int MAP_H = {height};', '',
             'struct Ring { uint8_t region; uint16_t first, count, tri_first, tri_count; };', '',
             'static const uint16_t POINTS[][2] = {']
    lines += [f'    {{{x}, {y}}},' for x, y in points]
    lines += ['};', '', 'static const uint16_t TRIANGLES[][3] = {']
    lines += [f'    {{{a}, {b}, {c}}},' for a, b, c in triangles]
    lines += ['};', '', 'static const Ring RINGS[] = {']
    lines += [f'    {{{", ".join(map(str, row))}}},' for row in rows]
    lines += ['};', '', '}  // namespace esphome::air_alerts_map', '']
    with open(target, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f'{len(rings)} rings, {len(points)} points, {len(triangles)} triangles, height {height}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
