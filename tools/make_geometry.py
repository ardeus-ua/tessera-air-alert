#!/usr/bin/env python3
"""geometry.h and the sensor's list of raions from OCHA's boundaries of Ukraine (HDX cod-ab-ukr, CC BY-IGO).

    python3 tools/make_geometry.py ukr_admin1.geojson ukr_admin2.geojson

Writes components/air_alerts_map/geometry.h and the RAIONS list of home_assistant/air_alerts.py.
"""
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The oblasts in the order of the tile's "My region" option and of the sensor's older 27-letter string.
ORDER = [
    'Автономна Республіка Крим', 'Волинська', 'Вінницька', 'Дніпропетровська', 'Донецька', 'Житомирська',
    'Закарпатська', 'Запорізька', 'Івано-Франківська', 'Київ', 'Київська', 'Кіровоградська', 'Луганська',
    'Львівська', 'Миколаївська', 'Одеська', 'Полтавська', 'Рівненська', 'Севастополь', 'Сумська', 'Тернопільська',
    'Харківська', 'Херсонська', 'Хмельницька', 'Черкаська', 'Чернівецька', 'Чернігівська',
]
WIDTH = 10000
TOLERANCE = 28      # in map units: about two pixels on a map 700 px wide
MIN_AREA = 1500     # smaller islands are left out, unless it is all a raion has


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


def loops(ring):
    """The simple rings of a ring that touches itself (rounding to the grid pinches narrow necks)."""
    path, seen, out = [], {}, []
    for p in ring:
        if p in seen:
            at = seen[p]
            loop = path[at:]
            for q in loop[1:]:
                del seen[q]
            del path[at + 1:]
            if len(loop) > 2:
                out.append(loop)
        else:
            seen[p] = len(path)
            path.append(p)
    if len(path) > 2:
        out.append(path)
    return [r for r in out if area(r)]


def thin(ring, tolerance, junctions):
    """Simplify a closed ring arc by arc between junctions, each arc the same way whichever neighbour walks it, so two
    neighbours keep one border and no gap opens between them."""
    cuts = [i for i, p in enumerate(ring) if p in junctions]
    if len(cuts) < 2:
        start = cuts[0] if cuts else ring.index(min(ring))
        ring = ring[start:] + ring[:start]
        cuts = [0, max(range(len(ring)), key=lambda i: math.dist(ring[0], ring[i]))]
    else:
        ring = ring[cuts[0]:] + ring[:cuts[0]]
        cuts = [i - cuts[0] for i in cuts]
    out = []
    for start, end in zip(cuts, cuts[1:] + [len(ring)]):
        arc = ring[start:end + 1] if end < len(ring) else ring[start:] + ring[:1]
        backwards = arc[::-1] < arc
        line = simplify(arc[::-1] if backwards else arc, tolerance)
        out += (line[::-1] if backwards else line)[:-1]
    return [p for i, p in enumerate(out) if p != out[i - 1]]


def shape(ring, tolerance, junctions):
    """Thin a ring and triangulate it; a finer tolerance when the coarse one folds it over."""
    for t in (tolerance, tolerance / 2, tolerance / 4, 0):
        out = thin(ring, t, junctions)
        if len(out) < 3:
            continue
        if area(out) < 0:
            out = out[::-1]
        try:
            return out, triangulate(out)
        except ValueError:
            continue
    raise ValueError('cannot triangulate a ring')


def read(source, level):
    """[(oblast index, the unit's Ukrainian name, its outer rings projected)], in the file's order."""
    with open(source, encoding='utf-8') as f:
        features = json.load(f)['features']
    squeeze = math.cos(math.radians(48.4))
    out = []
    for feature in sorted(features, key=lambda f: f['properties'][f'adm{level}_pcode']):
        p, g = feature['properties'], feature['geometry']
        polygons = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        rings = [[(lon * squeeze, -lat) for lon, lat, *_ in polygon[0][:-1]] for polygon in polygons]
        out.append((ORDER.index(p['adm1_name1']), p[f'adm{level}_name1'], rings))
    return out


def main(oblast_file, raion_file):
    oblasts, raions = read(oblast_file, 1), read(raion_file, 2)
    every = [p for _, _, rings in oblasts for ring in rings for p in ring]
    x0, y0 = min(p[0] for p in every), min(p[1] for p in every)
    scale = WIDTH / (max(p[0] for p in every) - x0)
    height = math.ceil((max(p[1] for p in every) - y0) * scale)

    def scaled(units):
        for _, _, rings in units:
            out = [[(round((x - x0) * scale), round((y - y0) * scale)) for x, y in ring] for ring in rings]
            yield [loop for r in out for loop in loops([p for i, p in enumerate(r) if p != r[i - 1]])]

    # A junction: a point where borders part, so it has more than two neighbours in all the rings together.
    near = {}
    for rings in scaled(raions):
        for ring in rings:
            for i, p in enumerate(ring):
                near.setdefault(p, set()).update((ring[i - 1], ring[(i + 1) % len(ring)]))
    junctions = {p for p, others in near.items() if len(others) > 2}

    def shapes(units, tolerance):
        found = []
        for index, rings in enumerate(scaled(units)):
            biggest = max(rings, key=lambda r: abs(area(r)))
            for ring in rings:
                if ring is biggest or abs(area(ring)) >= MIN_AREA:
                    out, tris = shape(ring, tolerance, junctions)
                    found.append((index, out, tris))
        # Large to small, so a city lies over the raion around it.
        found.sort(key=lambda r: -abs(area(r[1])))
        return found

    points, triangles, rows, borders = [], [], [], []
    for index, ring, tris in shapes(raions, TOLERANCE):
        first, tri_first = len(points), len(triangles)
        points += ring
        triangles += [tuple(first + i for i in t) for t in tris]
        rows.append((index, first, len(ring), tri_first, len(tris)))
    # An oblast's border: every edge of a raion that no other raion of the same oblast walks too.
    sides = {}
    for index, first, count, _, _ in rows:
        for i in range(count):
            a, b = first + i, first + (i + 1) % count
            key = frozenset((points[a], points[b]))
            sides.setdefault(key, (a, b, []))[2].append(raions[index][0])
    for a, b, found in sides.values():
        if len(found) == 1 or len(set(found)) > 1:
            borders.append((a, b, found[0], found[-1]))
    assert len(points) < 65536

    lines = ['#pragma once',
             '// Made by tools/make_geometry.py from OCHA cod-ab-ukr (HDX), CC BY-IGO, simplified.',
             '#include <cstdint>', '', 'namespace esphome::air_alerts_map {', '',
             f'constexpr int REGIONS = {len(ORDER)};', f'constexpr int RAIONS = {len(raions)};',
             f'constexpr int MAP_W = {WIDTH};', f'constexpr int MAP_H = {height};', '',
             'struct Ring { uint8_t raion; uint16_t first, count, tri_first, tri_count; };',
             'struct Border { uint16_t from, to; uint8_t region, other; };', '',
             '// The oblast of every raion.', 'static const uint8_t RAION_REGION[RAIONS] = {',
             '    ' + ', '.join(str(o) for o, _, _ in raions) + ',', '};', '',
             'static const uint16_t POINTS[][2] = {']
    lines += [f'    {{{x}, {y}}},' for x, y in points]
    lines += ['};', '', 'static const uint16_t TRIANGLES[][3] = {']
    lines += [f'    {{{a}, {b}, {c}}},' for a, b, c in triangles]
    lines += ['};', '', 'static const Ring RINGS[] = {']
    lines += [f'    {{{", ".join(map(str, row))}}},' for row in rows]
    lines += ['};', '', 'static const Border BORDERS[] = {']
    lines += [f'    {{{", ".join(map(str, row))}}},' for row in borders]
    lines += ['};', '', '}  // namespace esphome::air_alerts_map', '']
    (ROOT / 'components/air_alerts_map/geometry.h').write_text('\n'.join(lines), encoding='utf-8')

    script = ROOT / 'home_assistant/air_alerts.py'
    listed = ''.join(f'    ({o}, {name!r}),\n' for o, name, _ in raions)
    text, n = re.subn(r'(?s)(# BEGIN RAIONS[^\n]*\n).*?(# END RAIONS)', lambda m: f'{m[1]}RAIONS = [\n{listed}]\n{m[2]}',
                      script.read_text(encoding='utf-8'))
    assert n == 1
    script.write_text(text, encoding='utf-8')
    print(f'{len(raions)} raions, {len(rows)} rings, {len(points)} points, {len(triangles)} triangles, height {height}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
