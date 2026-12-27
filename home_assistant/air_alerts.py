#!/usr/bin/env python3
"""The sensor of the Air raid map: prints the threat level of every raion from siren.pp.ua, packed.

One character for three raions, two bits each (0 none, 1 yellow level, 2 red level), in the order of RAIONS. On any
failure it prints nothing and exits with 1, so the tile says "no data" and never shows a calm map it cannot know.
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

# The oblasts, in the order of the tile's map (components/air_alerts_map/geometry.h).
ORDER = [
    'Автономна Республіка Крим', 'Волинська область', 'Вінницька область', 'Дніпропетровська область',
    'Донецька область', 'Житомирська область', 'Закарпатська область', 'Запорізька область',
    'Івано-Франківська область', 'м. Київ', 'Київська область', 'Кіровоградська область', 'Луганська область',
    'Львівська область', 'Миколаївська область', 'Одеська область', 'Полтавська область', 'Рівненська область',
    'м. Севастополь', 'Сумська область', 'Тернопільська область', 'Харківська область', 'Херсонська область',
    'Хмельницька область', 'Черкаська область', 'Чернівецька область', 'Чернігівська область',
]
# The raions of the map, written by tools/make_geometry.py: (place of the oblast in ORDER, name).
# BEGIN RAIONS
RAIONS = [
    (0, 'Бахчисарайський'),
    (0, 'Білогірський'),
    (0, 'Джанкойський'),
    (0, 'Євпаторійський'),
    (0, 'Керченський'),
    (0, 'Курманський'),
    (0, 'Перекопський'),
    (0, 'Сімферопольський'),
    (0, 'Феодосійський'),
    (0, 'Ялтинський'),
    (2, 'Вінницький'),
    (2, 'Гайсинський'),
    (2, 'Жмеринський'),
    (2, 'Могилів-Подільський'),
    (2, 'Тульчинський'),
    (2, 'Хмільницький'),
    (1, 'Володимирський'),
    (1, 'Камінь-Каширський'),
    (1, 'Ковельський'),
    (1, 'Луцький'),
    (3, 'Дніпровський'),
    (3, "Кам'янський"),
    (3, 'Криворізький'),
    (3, 'Нікопольський'),
    (3, 'Самарівський'),
    (3, 'Павлоградський'),
    (3, 'Синельниківський'),
    (4, 'Бахмутський'),
    (4, 'Волноваський'),
    (4, 'Горлівський'),
    (4, 'Донецький'),
    (4, 'Кальміуський'),
    (4, 'Краматорський'),
    (4, 'Маріупольський'),
    (4, 'Покровський'),
    (5, 'Бердичівський'),
    (5, 'Житомирський'),
    (5, 'Коростенський'),
    (5, 'Звягельський'),
    (6, 'Берегівський'),
    (6, 'Мукачівський'),
    (6, 'Рахівський'),
    (6, 'Тячівський'),
    (6, 'Ужгородський'),
    (6, 'Хустський'),
    (7, 'Бердянський'),
    (7, 'Василівський'),
    (7, 'Запорізький'),
    (7, 'Мелітопольський'),
    (7, 'Пологівський'),
    (8, 'Верховинський'),
    (8, 'Івано-Франківський'),
    (8, 'Калуський'),
    (8, 'Коломийський'),
    (8, 'Косівський'),
    (8, 'Надвірнянський'),
    (10, 'Чорнобильська зона відчуження'),
    (10, 'Білоцерківський'),
    (10, 'Бориспільський'),
    (10, 'Броварський'),
    (10, 'Бучанський'),
    (10, 'Вишгородський'),
    (10, 'Обухівський'),
    (10, 'Фастівський'),
    (11, 'Голованівський'),
    (11, 'Кропивницький'),
    (11, 'Новоукраїнський'),
    (11, 'Олександрійський'),
    (12, 'Алчевський'),
    (12, 'Довжанський'),
    (12, 'Луганський'),
    (12, 'Ровеньківський'),
    (12, 'Сватівський'),
    (12, 'Сіверськодонецький'),
    (12, 'Старобільський'),
    (12, 'Щастинський'),
    (13, 'Дрогобицький'),
    (13, 'Золочівський'),
    (13, 'Львівський'),
    (13, 'Самбірський'),
    (13, 'Стрийський'),
    (13, 'Шептицький'),
    (13, 'Яворівський'),
    (14, 'Баштанський'),
    (14, 'Вознесенський'),
    (14, 'Миколаївський'),
    (14, 'Первомайський'),
    (15, 'Березівський'),
    (15, 'Білгород-Дністровський'),
    (15, 'Болградський'),
    (15, 'Ізмаїльський'),
    (15, 'Одеський'),
    (15, 'Подільський'),
    (15, 'Роздільнянський'),
    (16, 'Кременчуцький'),
    (16, 'Лубенський'),
    (16, 'Миргородський'),
    (16, 'Полтавський'),
    (17, 'Вараський'),
    (17, 'Дубенський'),
    (17, 'Рівненський'),
    (17, 'Сарненський'),
    (19, 'Конотопський'),
    (19, 'Охтирський'),
    (19, 'Роменський'),
    (19, 'Сумський'),
    (19, 'Шосткинський'),
    (20, 'Кременецький'),
    (20, 'Тернопільський'),
    (20, 'Чортківський'),
    (21, 'Богодухівський'),
    (21, 'Ізюмський'),
    (21, 'Берестинський'),
    (21, "Куп'янський"),
    (21, 'Лозівський'),
    (21, 'Харківський'),
    (21, 'Чугуївський'),
    (22, 'Бериславський'),
    (22, 'Генічеський'),
    (22, 'Каховський'),
    (22, 'Скадовський'),
    (22, 'Херсонський'),
    (23, "Кам'янець-Подільський"),
    (23, 'Хмельницький'),
    (23, 'Шепетівський'),
    (24, 'Звенигородський'),
    (24, 'Золотоніський'),
    (24, 'Уманський'),
    (24, 'Черкаський'),
    (25, 'Вижницький'),
    (25, 'Дністровський'),
    (25, 'Чернівецький'),
    (26, 'Корюківський'),
    (26, 'Ніжинський'),
    (26, 'Новгород-Сіверський'),
    (26, 'Прилуцький'),
    (26, 'Чернігівський'),
    (9, 'Київ'),
    (18, 'Севастополь'),
]
# END RAIONS
# Cities that siren.pp.ua lists beside the oblasts, and the raion each is drawn as.
CITIES = {
    'м. Запоріжжя та Запорізька територіальна громада': ('Запорізька область', 'Запорізький'),
    'м. Харків та Харківська територіальна громада': ('Харківська область', 'Харківський'),
    'м. Миколаїв та Миколаївська територіальна громада': ('Миколаївська область', 'Миколаївський'),
}
# Names siren.pp.ua has not changed yet, or spells another way than the map.
RENAMED = {'Красноградський': 'Берестинський', 'Володимир-Волинський': 'Володимирський',
           'Сєвєродонецький': 'Сіверськодонецький'}
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'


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


def plain(name):
    """A district's name to compare by: no "район", no apostrophe, today's name."""
    name = name.replace(' район', '').strip()
    name = RENAMED.get(name, name)
    return ''.join(c for c in name.lower() if c not in "'’ʼ`")


def index(states):
    """Every region id -> the places in RAIONS it paints."""
    paints = {}
    by_oblast = {}
    for i, (oblast, name) in enumerate(RAIONS):
        by_oblast.setdefault(oblast, {})[plain(name)] = i

    def walk(node, oblast, raions):
        if node.get('regionType') == 'District':
            found = by_oblast[oblast].get(plain(node['regionName']))
            # A district the map does not know paints its whole oblast: too much rather than nothing.
            if found is not None:
                raions = [found]
        paints[node['regionId']] = raions
        for child in node.get('regionChildIds') or []:
            walk(child, oblast, raions)

    for state in states:
        name = state['regionName']
        city = CITIES.get(name)
        if city:
            name = city[0]
        if name not in ORDER:
            continue
        oblast = ORDER.index(name)
        everything = list(by_oblast[oblast].values())
        walk(state, oblast, [by_oblast[oblast][plain(city[1])]] if city else everything)
    return paints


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


def levels(alerts, states):
    paints = index(states)
    out = [0] * len(RAIONS)
    for region in alerts:
        for alert in region['activeAlerts']:
            if alert['type'] == 'AIR' and not is_stuck(region, alert):
                for i in paints.get(region['regionId'], []):
                    out[i] = max(out[i], 2 if is_red(alert) else 1)
    return out


def pack(values):
    values = values + [0] * (-len(values) % 3)
    return ''.join(ALPHABET[values[i] + 4 * values[i + 1] + 16 * values[i + 2]] for i in range(0, len(values), 3))


def main():
    alerts = get('alerts')
    # Crimea is always listed, so an empty answer is a broken one.
    if not isinstance(alerts, list) or not alerts:
        raise ValueError('no alerts in the answer')
    states = tree()
    known = index(states)
    if any(r['regionId'] not in known and r['regionId'] != '0' for r in alerts):
        states = tree(fresh=True)
    print(pack(levels(alerts, states)))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:  # noqa: BLE001
        print(f'air_alerts: {error}', file=sys.stderr)
        sys.exit(1)
