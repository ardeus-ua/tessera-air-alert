#!/usr/bin/env python3
"""The sensor of the Air raid map: prints one letter per region from siren.pp.ua.

The colour follows the threat level, not the area: A: red level anywhere in the region, P: yellow level only
(drones and other early warnings), N: none. On any failure it prints nothing and exits with 1,
so the tile says "no data" and never shows a calm map it cannot know.
"""
import json
import os
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone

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
    """Every region id -> its place in ORDER."""
    places = {}

    def walk(node, place):
        places[node['regionId']] = place
        for child in node.get('regionChildIds') or []:
            walk(child, place)

    for state in states:
        oblast = CITIES.get(state['regionName'], state['regionName'])
        if oblast in ORDER:
            walk(state, ORDER.index(oblast))
    return places


def is_red(alert):
    """Yellow only when the answer says so: an alert without a level counts as red."""
    levels = [level.get('alertLevel') for level in alert.get('activeAlertLevels') or []]
    return not levels or any(level != 'Yellow' for level in levels)


def is_stuck(region, alert):
    """A community by the front can keep an alert for months, which would paint its whole oblast for good."""
    if region.get('regionType') != 'Community':
        return False
    try:
        since = datetime.strptime(alert['lastUpdate'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc)
    except (KeyError, ValueError):
        return False
    return (datetime.now(timezone.utc) - since).total_seconds() > 86400


def letters(alerts, states):
    places = index(states)
    red, yellow = set(), set()
    for region in alerts:
        place = places.get(region['regionId'])
        for alert in region['activeAlerts']:
            if place is not None and alert['type'] == 'AIR' and not is_stuck(region, alert):
                (red if is_red(alert) else yellow).add(place)
    return ''.join('A' if i in red else 'P' if i in yellow else 'N' for i in range(len(ORDER)))


def main():
    alerts = get('alerts')
    # Crimea is always listed, so an empty answer is a broken one.
    if not isinstance(alerts, list) or not alerts:
        raise ValueError('no alerts in the answer')
    states = tree()
    known = index(states)
    if any(r['regionId'] not in known and r['regionId'] != '0' for r in alerts):
        states = tree(fresh=True)
    print(letters(alerts, states))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:  # noqa: BLE001
        print(f'air_alerts: {error}', file=sys.stderr)
        sys.exit(1)
