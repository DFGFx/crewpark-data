#!/usr/bin/env python3
"""Builds everything CrewPark reads, into one folder that GitHub Pages serves.

    python3 -I tools/build.py <parkfree-to/web/data> <output folder> [our own newer Toronto rebuild]

Only JSON is read from ParkFreeTO (MIT code, open data); none of its code is run.
"""
import collections, datetime, glob, hashlib, json, math, os, re, shutil, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = sys.argv[1].rstrip('/') + '/', sys.argv[2].rstrip('/') + '/'
TOR = sys.argv[3].rstrip('/') + '/' if len(sys.argv) > 3 else SRC     # Toronto's curbs; the rest always comes from SRC
CITY = re.compile(r'\([A-Z][^)]*\)$')                                   # streets outside Toronto end in their city
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
load = lambda p: json.load(open(p, encoding='utf-8'))
dump = lambda x: json.dumps(x, separators=(',', ':'), ensure_ascii=False)


def write(name, text):
    with open(OUT + name, 'w', encoding='utf-8') as f: f.write(text)


def group(items, cap, prefix):
    """Packs small pieces into files of about `cap` characters. Returns which file holds which piece."""
    where, n, cur, size = {}, 0, {}, 0
    def flush():
        nonlocal n, cur, size
        if cur: write(f'{prefix}{n}.json', '{' + ',\n'.join(json.dumps(k) + ':' + v for k, v in cur.items()) + '}'); n += 1; cur = {}; size = 0
    for k, s in items:
        if cur and size + len(s) > cap: flush()
        cur[k] = s; size += len(s); where[k] = n
    flush(); return where


def curbs():
    """Every curb and its rules: ParkFreeTO's zoom 14 tiles, joined four by four."""
    groups = collections.defaultdict(list)
    for src in {SRC, TOR}:
        for f in glob.glob(src + 'tiles/14/*/*.json'):
            x, y = int(f.split('/')[-2]), int(os.path.basename(f)[:-5]); groups[(x >> 2, y >> 2)].append((f, src))
    out, count = {}, 0
    for (gx, gy), fs in groups.items():
        rules, streets, rows, seen = {}, {}, [], set()
        for f, src in sorted(fs):
            d = load(f)
            for p in d['f']:
                out_of_town = bool(CITY.search(p[4] or ''))
                if src != (SRC if out_of_town else TOR) or (p[0], src) in seen: continue
                tag = 'g' if out_of_town else ''                    # two builds, two sets of rule numbers
                rules.update({tag + i: d['r'][i] for i in (p[5] or '').split(',') if i in d['r']}); p[5] = ','.join(tag + i for i in p[5].split(',')) if p[5] else p[5]
                seen.add((p[0], src)); c = [round(v * 1e5) for v in p[6]]
                # ids outside Toronto start at a million so app versions up to 0.6 can tell them apart
                rows.append([p[0] + (1000000 if out_of_town else 0), 0 if p[2] == 'L' else 1, (p[3] or '')[:9], streets.setdefault(p[4], len(streets)), p[5],
                             c[:2] + [c[i] - c[i - 2] for i in range(2, len(c))], p[9], p[10]])
        sides = [''] + sorted({p[2] for p in rows} - {''}); cross = [''] + sorted(({p[6] for p in rows} | {p[7] for p in rows}) - {'', None})
        si, ci = {v: i for i, v in enumerate(sides)}, {v: i for i, v in enumerate(cross)}
        for p in rows: p[2] = si[p[2]]; p[6] = ci.get(p[6], 0); p[7] = ci.get(p[7], 0)
        out[(gx, gy)] = dump({'r': rules, 'st': list(streets), 'cp': sides, 'cr': cross, 'f': rows}); count += len(rows)
    near = lambda k: sum(((k[0] >> i & 1) << (2 * i)) | ((k[1] >> i & 1) << (2 * i + 1)) for i in range(12))   # keep neighbours together
    return group([(f'{k[0]}_{k[1]}', out[k]) for k in sorted(out, key=near)], 1.9e6, 'map'), count


def height(s):
    m = re.search(r"[Hh]eight[^0-9]*(\d+)'\s*(\d+)?", s or '')
    if m: return round((int(m[1]) * 12 + int(m[2] or 0)) * .0254, 2)
    m = re.search(r'[Hh]eight[^0-9]*(\d\.\d+)\s*m', s or ''); return float(m[1]) if m else None


def lots():
    """Green P's current rates, OpenStreetMap lots with operators' posted rates, and the lots kept by hand here."""
    g, op, ix, own = load(SRC + 'greenp.json'), load(SRC + 'operator_rates.json'), load(SRC + 'offstreet/index.json'), load(HERE + '/lots/gtha.json')['lots']
    out = []
    for c in g['carparks']:
        row = dict(id='gp' + c['id'], n=c['name'], ll=[c['lon'], c['lat']], form='garage' if c['type'] == 'garage' else 'surface', ht=c['max_height'], cap=c['capacity'], half=c['half_hour'],
                   per=[{k: p[k] for k in ('title', 'days', 'hol', 'partial', 'items')} for p in c['periods']], chg=c['changing_rates'] or None,
                   notes=[n for n in c['notes'] if 'onthly' not in n and 'MONTHLY' not in n] or None, un=c['unparsed'] or None, url=c['url'], src='gp')
        out.append({k: v for k, v in row.items() if v is not None})
    for f in ix['lots']:
        if f['src'] == 'greenp': continue
        o = op['lots'].get(f['id'])
        if o and o['status'] in ('Customers only', 'Not public', 'Not parking'): continue
        if f['acc'] == 'customers' and not (o and o['status'] == 'Rate found'): continue
        if 'customer' in ' '.join([f['n']] + (f.get('notes') or [])).lower(): continue
        d = {k: f[k] for k in ('id', 'n', 'll', 'form', 'ht', 'cap', 'acc', 'fee', 'mx', 'hrs', 'r', 'url', 'notes') if f.get(k) is not None}
        if o and o['status'] in ('Rate found', 'Free'):
            d['o'] = {k: o[k] for k in ('hourly', 'daymax', 'evening_weekend', 'hours', 'notes', 'source', 'url', 'match') if o.get(k)}
            if o['status'] == 'Free': d['fee'] = 'free'
            if not d.get('ht') and height(o.get('notes')): d['ht'] = height(o['notes'])
            if d['n'].lower() in ('underground parking', 'multi-storey parking') or d['n'].startswith('Parking'): d['n'] = o.get('matched') or d['n']
        d['src'] = 'osm'; out.append(d)
    out += [{**x, 'src': 'city'} for x in own]
    write('lots.json', dump({'rates': g['fetched_at'], 'op': op['built'], 'osm': ix['sources']['osm']['as_of'], 'lots': out}))
    return {'greenp': len(g['carparks']), 'other': len(out) - len(g['carparks']) - len(own), 'gtha': len(own)}


where, ncurbs = curbs()
finds = sorted(os.path.basename(f)[:-5] for f in glob.glob(SRC + 'search/*.json'))
find = group([(k, dump(load(f'{SRC}search/{k}.json'))) for k in finds], 2.4e6, 'find')
nlots = lots()
write('spots.json', open(HERE + '/lots/spots.json', encoding='utf-8').read())
tick, ticks = {}, 0
if os.path.exists(HERE + '/tickets/tickets.json'):                     # made by tools/tickets.py on GitHub
    t = load(HERE + '/tickets/tickets.json'); ticks = t['bins']
    tick = group([(k, dump(v)) for k, v in sorted(t['tiles'].items())], 6e5, 'tick')
    write('tickets.json', dump({k: v for k, v in t.items() if k != 'tiles'}))
write('index.json', dump({'map': where, 'find': find, 'tick': tick}))
if os.environ.get('CLOSURES') and os.path.exists(os.environ['CLOSURES']): write('gta-closures.json', dump(load(os.environ['CLOSURES'])))   # made by tools/closures.py
shutil.copy(HERE + '/LICENSES.md', OUT + 'LICENSES.md')
files = {os.path.basename(f): hashlib.sha256(open(f, 'rb').read()).hexdigest()[:10] for f in sorted(glob.glob(OUT + '*.json'))}
now = datetime.datetime.now(datetime.timezone.utc)
write('manifest.json', json.dumps({'v': int(now.strftime('%Y%m%d%H%M')), 'built': now.strftime('%Y-%m-%d'), 'rules': load(TOR + 'meta.json')['built'][:10],
                                   'counts': {'curbs': ncurbs, **nlots, 'ticketSpots': ticks}, 'files': files}, indent=1))
write('.nojekyll', ''); write('index.html', '<!DOCTYPE html><meta charset="utf-8"><title>CrewPark data</title><p>The open data behind CrewPark. See <a href="LICENSES.md">sources and licences</a>.</p>')
print(open(OUT + 'manifest.json').read()[:260], round(sum(map(os.path.getsize, glob.glob(OUT + '*'))) / 1e6), 'MB')
