#!/usr/bin/env python3
"""The sensor of the Air raid map: prints one letter per region from siren.pp.ua.

A: air raid in the whole region, P: in a part of it, N: none. On any failure it prints nothing and exits with 1,
so the tile says "no data" and never shows a calm map it cannot know.
"""
import json
import os
import sys
import tempfile
import time
import urllib.request

API = 'https://siren.pp.ua/api/v3/'
CACHE = os.path.join(tempfile.gettempdir(), 'air_alerts_regions.json')

# The order of the tile's map (components/air_alerts_map/geometry.h).
ORDER = [
    'Автономна Республіка Крим', 'Волинська область', 'Вінницька область', 'Дніпропетровська область',
    'Донецька область', 'Житомирська область', 'Закарпатська область', 'Запорізька область',
    'Івано-Франківська область', 'м. Київ', 'Київська область', 'Кіровоградська область', 'Луганська область',
    'Львівська область', 'Миколаївська область', 'Одеська область', 'Полтавська область', 'Рівненська область',
    'м. Севастополь', 'Сумська область', 'Тернопільська область', 'Харківська область', 'Херсонська область',
    'Хмельницька область', 'Черкаська область', 'Чернівецька область', 'Чернігівська область',
]
# Cities that siren.pp.ua lists beside the oblasts: on the map they are a part of theirs.
CITIES = {
    'м. Запоріжжя та Запорізька територіальна громада': 'Запорізька область',
    'м. Харків та Харківська територіальна громада': 'Харківська область',
    'м. Миколаїв та Миколаївська територіальна громада': 'Миколаївська область',
}


def get(path):
    request = urllib.request.Request(API + path, headers={'User-Agent': 'air-alerts-map'})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def tree(fresh=False):
    """The region tree, kept for a day: it is 200 KB and hardly ever changes."""
    if not fresh and os.path.exists(CACHE) and time.time() - os.path.getmtime(CACHE) < 86400:
        with open(CACHE, encoding='utf-8') as f:
            return json.load(f)
    states = get('regions')['states']
    with open(CACHE, 'w', encoding='utf-8') as f:
        json.dump(states, f)
    return states


def index(states):
    """Every region id -> (place in ORDER, whether it is the whole region), and the districts of each place."""
    places, districts = {}, {}

    def walk(node, place, whole):
        places[node['regionId']] = (place, whole)
        if node.get('regionType') == 'District':
            districts.setdefault(place, set()).add(node['regionId'])
        for child in node.get('regionChildIds') or []:
            walk(child, place, False)

    for state in states:
        name = state['regionName']
        oblast = CITIES.get(name, name)
        if oblast in ORDER:
            walk(state, ORDER.index(oblast), name not in CITIES)
    return places, districts


def letters(alerts, states):
    places, districts = index(states)
    whole, part = set(), {}
    for region in alerts:
        if not any(a['type'] == 'AIR' for a in region['activeAlerts']):
            continue
        place, is_whole = places.get(region['regionId'], (None, False))
        if place is None:
            continue
        if is_whole:
            whole.add(place)
        else:
            part.setdefault(place, set()).add(region['regionId'])
    # Every district under alert is the whole region under alert.
    whole |= {p for p, ids in part.items() if p in districts and districts[p] <= ids}
    return ''.join('A' if i in whole else 'P' if i in part else 'N' for i in range(len(ORDER)))


def main():
    alerts = get('alerts')
    # Crimea is always listed, so an empty answer is a broken one.
    if not isinstance(alerts, list) or not alerts:
        raise ValueError('no alerts in the answer')
    states = tree()
    known = index(states)[0]
    if any(r['regionId'] not in known and r['regionId'] != '0' for r in alerts):
        states = tree(fresh=True)
    print(letters(alerts, states))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:  # noqa: BLE001
        print(f'air_alerts: {error}', file=sys.stderr)
        sys.exit(1)
