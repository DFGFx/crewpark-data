#!/usr/bin/env python3
"""Road closures outside Toronto, from York Region's and Brampton's open feeds, in the same shape as ParkFreeTO's Toronto list.
    python3 -I tools/closures.py <output closures.json> [the live copy, kept for a city whose feed doesn't answer]
Two small requests a day. Toronto's own closures are read live by the app instead."""
import datetime, json, os, re, sys, urllib.request, xml.etree.ElementTree as ET
UA = {'User-Agent': 'CrewPark open data (support@dfgfx.media)'}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read(5_000_000)
flat = lambda s, n=400: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s or '')).strip(' •')[:n]
iso = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
inside = lambda p: -80.6 < p[0] < -78.2 and 42.9 < p[1] < 44.7
def full(text): return bool(re.search(r'\bclos(?:ed|ure)\b', text, re.I)) and not re.search(r'lane (?:closure|reduction|restriction)|reduced to|one lane|lanes? (?:will be|is|are) (?:closed|reduced)|shoulder', text, re.I)
def york():
    out = []
    for i in ET.fromstring(get('https://ww5.yorkmaps.ca/wazedata/wazedata.xml')).iter('incident'):
        t = lambda k: (i.findtext('.//' + k) or '').strip(); n = [float(x) for x in t('polyline').split()]; line = [[round(n[j + 1], 6), round(n[j], 6)] for j in range(0, len(n) - 1, 2)]; line = [p for j, p in enumerate(line) if not j or p != line[j - 1]]
        if not line or not all(map(inside, line)) or not t('starttime') or not t('endtime'): continue
        d = flat(t('description')); out.append({'title': flat(t('street'), 90) or 'Road work', 'desc': d, 'full': t('type') == 'ROAD_CLOSED' and full(d), **({'line': line} if len(line) > 1 else {'line': None, 'pt': line[0]}), 'start': t('starttime'), 'end': t('endtime'), 'src': 'York Region'})
    return out
def brampton():
    out = []
    for f in json.loads(get('https://services3.arcgis.com/rl7ACuZkiFsmDA2g/arcgis/rest/services/BramptonWorks_OpenData/FeatureServer/3/query?where=1%3D1&outFields=STREET,PROJECTLOCATION,BODY,LISTINGSTARTDATETIME,LISTINGENDDATETIME&outSR=4326&f=geojson'))['features']:
        p, g = f['properties'], f.get('geometry') or {}; ls = g.get('coordinates') if g.get('type') == 'MultiLineString' else [g['coordinates']] if g.get('type') == 'LineString' else []
        for l in ls:
            if len(l) > 1 and all(map(inside, l)) and p['LISTINGSTARTDATETIME'] and p['LISTINGENDDATETIME']:
                out.append({'title': flat(f"{p['STREET']}, {p['PROJECTLOCATION'] or ''}", 120).strip(', '), 'desc': flat(p['BODY']), 'full': True, 'line': [[round(x, 6), round(y, 6)] for x, y, *_ in l], 'start': iso(p['LISTINGSTARTDATETIME']), 'end': iso(p['LISTINGENDDATETIME']), 'src': 'City of Brampton'})
    return out
old = {}
if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
    try: old = json.load(open(sys.argv[2]))
    except Exception: pass
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); items = []
for name, f in (('York Region', york), ('City of Brampton', brampton)):
    try: got = f()
    except Exception as e: got = [x for x in old.get('items', []) if x.get('src') == name]; print(f'{name} did not answer ({str(e)[:80]}), so its last list stays')
    items += [x for x in got if x['end'] > now[:10]]; print(name, len(got))
json.dump({'items': items}, open(sys.argv[1], 'w'), separators=(',', ':'), ensure_ascii=False)
