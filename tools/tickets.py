#!/usr/bin/env python3
"""Turns Toronto's parking ticket files into "on how many days was a ticket written on this block, at these hours".

    python3 -I tools/tickets.py <parkfree-to/web/data/search> <folder with the ticket zips> <output.json>

Only tickets written on streets count. Tickets in lots, on private property, and for how a car was parked (blocking a
driveway, too far from the curb) are left out. No plates or people are in the City's files, and none are kept here.
Output, per map tile and street: [lon, lat, weekdays with a ticket in each of eight 3-hour blocks, the same for weekends, weekdays with an overstay ticket, weekends with one].
Days, not tickets: ten tickets in one sweep is one day, which is what a chance needs
"""
import collections, csv, datetime, glob, io, json, math, os, re, sys, zipfile
SEARCH, ZIPS, OUT = sys.argv[1].rstrip('/') + '/', sys.argv[2].rstrip('/') + '/', sys.argv[3]
STREET = {'5', '9', '403', '8', '402', '28', '415', '414', '419', '417', '416', '322', '207', '208', '1', '29', '2', '6', '15'}
OVER = {'2', '6'}                       # parked longer than 3 hours, or longer than the sign allows
AB = {'street': 'st', 'str': 'st', 'avenue': 'ave', 'av': 'ave', 'road': 'rd', 'boulevard': 'blvd', 'boul': 'blvd', 'drive': 'dr', 'crescent': 'cres', 'cr': 'cres', 'court': 'crt', 'ct': 'crt',
      'place': 'pl', 'parkway': 'pkwy', 'terrace': 'ter', 'terr': 'ter', 'gardens': 'gdns', 'square': 'sq', 'heights': 'hts', 'circle': 'crcl', 'cir': 'crcl', 'trail': 'trl', 'grove': 'grv', 'park': 'pk', 'gate': 'gt', 'circuit': 'crct', 'pathway': 'ptwy', 'ln': 'lane',
      'west': 'w', 'east': 'e', 'north': 'n', 'south': 's'}
def key(s):
    w = re.sub(r"[^a-z0-9 ]", ' ', (s or '').lower().replace("'", ' ').replace('’', ' ')).split()
    if len(w) > 2 and w[0] in ('mc', 'mac', 'd', 'o', 'l'): w = [w[0] + w[1]] + w[2:]      # MC CAUL is McCaul, D ARCY is D'Arcy
    for i in range(len(w) - 1, 0, -1):
        if w[i] == 's' and i < len(w) - 1 and len(w[i - 1]) > 2: w[i - 1:i + 1] = [w[i - 1] + 's']   # "john s" is John's
    return ' '.join([w[0]] + [AB.get(x, x) for x in w[1:]]) if w else ''

odd = []
def when(s):
    """20250106 from 20250106, 2025-01-06T00:00:00, 01/06/2025 or 6-Jan-25."""
    s = s.strip(); g = re.match(r'(20\d\d)\D?(\d\d?)\D?(\d\d?)', s)
    if g: return f'{g[1]}{int(g[2]):02}{int(g[3]):02}'
    g = re.match(r'(\d\d?)/(\d\d?)/(20\d\d)', s)
    if g: return f'{g[3]}{int(g[1]):02}{int(g[2]):02}'
    for f in ('%d-%b-%y', '%d-%b-%Y', '%d%b%Y', '%b %d, %Y'):
        try: return datetime.datetime.strptime(s.split(' ')[0] if ',' not in s else s, f).strftime('%Y%m%d')
        except ValueError: pass
    return ''
addr = {}
for f in glob.glob(SEARCH + '?.json'):
    for name, v in json.load(open(f)).items():
        if not isinstance(v, dict): continue
        k = key(name); d = addr.setdefault(k, {})
        for n, ll in v.items():
            m = re.match(r'\d+', n)
            if m: d.setdefault(int(m[0]), ll)
nums = {k: sorted(d) for k, d in addr.items()}
corners = {}
for name, ll in json.load(open(SEARCH + 'x.json')).items():
    p = [key(x) for x in name.split('/')]
    for a in p:
        for b in p:
            if a != b: corners.setdefault((a, b), ll)

def place(l1, l2, l3, l4):
    """(street, lon, lat) or None. By address, else by the corner it is written as beside."""
    m = re.match(r'^(?:REAR |R )?(\d+)[A-Z]?(?:\s*[-/,]\s*\d+[A-Z]?)?(?:\s+[A-H](?=\s+\w+\s))?\s+(.+)$', l2)
    if m:
        k, n = key(m[2]), int(m[1]); d = addr.get(k)
        if not d: return None
        if n not in d:
            import bisect
            ns = nums[k]; i = bisect.bisect(ns, n); near = [x for x in ns[max(0, i - 3):i + 3] if abs(x - n) <= 30]
            if not near: return None
            n = min(near, key=lambda x: (abs(x - n) + (x - n) % 2 * 4))
        return (k, *d[n])
    k, b = key(l2), key(l4); ll = corners.get((k, b)); return (k, *ll) if ll else None

bins = collections.defaultdict(lambda: [0] * 18); cache = {}; had = set(); lost = collections.Counter(); sample = {}; shown = {}; seen = kept = 0; years = set(); fines = collections.defaultdict(collections.Counter); hol = 0
files = sorted(glob.glob(ZIPS + '*.zip')); assert files, 'no ticket files'
for zf in files:
    z = zipfile.ZipFile(zf)
    for name in z.namelist():
        if not name.lower().endswith('.csv'): continue
        head = z.open(name).read(4); enc = 'utf-16' if head[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig'
        rows = csv.DictReader(line.replace('\0', '') for line in io.TextIOWrapper(z.open(name), encoding=enc, errors='replace') if line.strip(' \0\r\n,'))   # 2025 starts with an empty line
        rows.fieldnames = [re.sub(r'\W+', '_', (h or '').strip().lower()) for h in rows.fieldnames]
        for r in rows:
            seen += 1; code = (r.get('infraction_code') or '').strip().split('.')[0]
            if name not in shown and len(shown) < 40: shown[name] = dict(r)
            if code not in STREET: continue
            d, t = when(r.get('date_of_infraction') or ''), (r.get('time_of_infraction') or '').strip().split('.')[0]
            t = t.replace(':', '')[:4].zfill(4) if ':' not in t or t.index(':') == 2 else ('0' + t.replace(':', ''))[:4]
            if not d and len(odd) < 6: odd.append((r.get('date_of_infraction'), r.get('time_of_infraction'), name))
            loc = tuple((r.get(f'location{i}') or '').strip().upper() for i in (1, 2, 3, 4))
            if loc not in cache: cache[loc] = place(*loc)
            p = cache[loc]
            why = 'place' if not p else 'date' if len(d) != 8 else 'time' if not t.isdigit() or int(t) > 2359 else ''
            if why: lost[name[-12:], why] += 1; sample.setdefault((name, why), dict(r)); continue
            day = datetime.date(int(d[:4]), int(d[4:6]), int(d[6:])); years.add(day.year); we = day.weekday() > 4; kept += 1
            b = (p[0], round(p[1] / .00075), round(p[2] / .00055)); o = day.toordinal()
            for slot in [(8 if we else 0) + int(t[:2]) // 3] + ([17 if we else 16] if code in OVER else []):
                if (b, slot, o) not in had: had.add((b, slot, o)); bins[b][slot] += 1
            try: fines[code][(day.year, round(float(r.get('set_fine_amount') or 0)))] += 1
            except ValueError: pass
# Mississauga: one file, addresses only, and its streets are kept as house number ranges
MIS = re.compile(r'prohibited|longer than|between 2|2:?00|2 a\.?m|hydrant|stop(?:ping)? (?:vehicle )?in|no stopping|meter|permit|time limit|pay', re.I); NOT = re.compile(r'private|municipal property|fire route|accessible|disabled|driveway|lane entrance|sidewalk|boulevard|facing|wrong', re.I)
SHORT = re.compile(r'longer than|time limit|expired', re.I); city = {}
for f in sorted(glob.glob(ZIPS + 'mississauga-*.csv')):
    rng = {}
    for g in glob.glob(SEARCH + '?.json'):
        for name, v in json.load(open(g)).items():
            if isinstance(v, list) and name.endswith(' mississauga'): rng.setdefault(key(name), []).extend(v)
    def spot(loc):
        m = re.match(r'^(\d+)[A-Z]?(?:\s*-\s*\d+)?\s+(.+)$', loc); v = m and rng.get(key(m[2]) + ' mississauga')
        if not v: return None
        n = int(m[1]); r = min(v, key=lambda r: (max(min(r[0], r[1]) - n, n - max(r[0], r[1]), 0), (n - r[0]) % 2)); off = max(min(r[0], r[1]) - n, n - max(r[0], r[1]), 0)
        if off > 30: return None
        u = .5 if r[0] == r[1] else max(0, min(1, (n - r[0]) / (r[1] - r[0]))); return key(m[2]) + ' mississauga', r[2] + (r[4] - r[2]) * u, r[3] + (r[5] - r[3]) * u
    memo, used, left, got, miss_, yr = {}, collections.Counter(), collections.Counter(), 0, 0, set()
    rows = csv.DictReader(io.StringIO(open(f, encoding='utf-8-sig').read())); rows.fieldnames = [h.strip().upper().replace(' ', '') for h in rows.fieldnames]
    for r in rows:
        v = ' '.join((r['VIODESCRIPTION'] or '').split())
        if NOT.search(v) or not MIS.search(v): left[v] += 1; continue
        used[v] += 1; loc = ' '.join((r['LOCATIONDESC1'] or '').upper().split()); memo.setdefault(loc, spot(loc)) if loc not in memo else None; p = memo[loc]
        if not p: miss_ += 1; continue
        x = (r['ISSUEDATE'] or '').strip(); day = datetime.datetime.fromtimestamp(int(x) / 1000 - 5 * 3600, datetime.timezone.utc).date() if x.isdigit() else None
        if not day: w = when(x); day = datetime.date(int(w[:4]), int(w[4:6]), int(w[6:])) if w else None
        t = re.search(r'(\d{1,2}):(\d\d)', r['ISSUETIME'] or ''); ap = re.search(r'([AP])M', (r['ISSUETIME'] or '').upper())
        if not day or not t: miss_ += 1; continue
        h = int(t[1]) % 12 + (12 if ap[1] == 'P' else 0) if ap else int(t[1]); we = day.weekday() > 4; yr.add(day.year); got += 1
        b = (p[0], round(p[1] / .00075), round(p[2] / .00055)); o = day.toordinal()
        for slot in [(8 if we else 0) + h // 3] + ([17 if we else 16] if SHORT.search(v) else []):
            if (b, slot, o) not in had: had.add((b, slot, o)); bins[b][slot] += 1
    print('Mississauga', got, 'counted,', miss_, 'not placed\n used', used.most_common(20), '\n left out', left.most_common(25))
    assert got > 20000, 'Mississauga gave too little'; city['mississauga'] = {'years': [int(re.search(r'20\d\d', f)[0])], 'weekdays': 261, 'weekends': 104, 'tickets': got}
def tile(lon, lat): a = math.radians(lat); return f'{int((lon + 180) / 360 * 4096)}_{int((1 - math.log(math.tan(a) + 1 / math.cos(a)) / math.pi) / 2 * 4096)}'
out = collections.defaultdict(lambda: collections.defaultdict(list)); n = 0
for (k, x, y), c in sorted(bins.items()):
    if sum(c[:16]) < 3: continue
    lon, lat = round(x * .00075, 5), round(y * .00055, 5); out[tile(lon, lat)][k].append([lon, lat, *c]); n += 1
last = max(years); fine = lambda c: next((f for (y, f), _ in fines[c].most_common() if y == last and f), None)
span = sorted(years)
json_out = {'years': span, 'weekdays': 261 * len(span), 'weekends': 104 * len(span), 'fines': {'over3h': fine('2'), 'noParking': fine('5'), 'noStopping': fine('9')}, 'bins': n, 'tickets': kept, 'city': city, 'src': json.load(open(ZIPS + 'src.json')) if os.path.exists(ZIPS + 'src.json') else []}
with open(OUT, 'w') as f:
    f.write(json.dumps({**json_out, 'tiles': {}}, separators=(',', ':'))[:-2] + '\n' + ',\n'.join(json.dumps(k) + ':' + json.dumps(v, separators=(',', ':')) for k, v in sorted(out.items())) + '}}\n')
street_rows = sum(1 for v in cache.values() if v)
print(json_out, 'rows read', seen, 'places found', street_rows, 'of', len(cache), 'MB', round(os.path.getsize(OUT) / 1e6, 1))
print('lost', dict(lost), 'odd dates', odd)
if len(years) < len(files): print('A FILE GAVE NOTHING', [(k, v) for k, v in shown.items() if str(last) not in k][:2]); sys.exit(1)
miss = collections.Counter(k[1] for k, v in cache.items() if not v); print('not found, e.g.', list(miss)[:12])
tot = sorted(1 - math.prod(1 - min(1, x / (261 * len(span))) for x in c[2:7]) for c in bins.values()); print('days with a ticket, weekday 6am-9pm, 10/25/50/75/90/97%:', [round(tot[int(len(tot) * q)], 3) for q in (.1, .25, .5, .75, .9, .97)])
top = sorted(bins.items(), key=lambda b: -sum(b[1][:16]))[:8]; print('busiest', [(k[0], sum(c[:16])) for k, c in top])
