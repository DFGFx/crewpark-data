#!/usr/bin/env python3
"""Gets the ticket files, but only if a city has put out new ones since last time.

    python3 -I tools/ticket_files.py <folder for the files> <tickets/tickets.json>

Toronto: the two newest years. Mississauga: the newest year. Both are yearly files, so most checks end after two small
requests. Prints 'new' or 'same'. The files hold offence, address, date and time: no plates, no people."""
import json, os, re, sys, time, urllib.parse, urllib.request
OUT, HAVE = sys.argv[1].rstrip('/') + '/', sys.argv[2]; os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'CrewPark open data (support@dfgfx.media)'}; note = lambda *a: print(*a, file=sys.stderr, flush=True)
def ask(u, t=60): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
def save(u, name):
    for i in range(3):
        try:
            with ask(u, 300) as r, open(OUT + name, 'wb') as f:
                while b := r.read(1 << 20): f.write(b)
            return
        except Exception as e: note(name, str(e)[:120]); time.sleep(20 * (i + 1))
    sys.exit(name + ' did not download')
tor = {}
for r in json.load(ask('https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show?id=parking-tickets'))['result']['resources']:
    m = re.search(r'(20[2-9]\d)', r['name'])
    if m and r['url'].lower().endswith('.zip'): tor[m[1]] = (r['url'], (r.get('last_modified') or '')[:10])
tor = {y: tor[y] for y in sorted(tor)[-2:]}; assert tor, 'no Toronto files listed'
mis = {}
try:
    for f in json.load(ask('https://data.mississauga.ca/api/search/v1/collections/all/items?limit=25&q=' + urllib.parse.quote('Parking Tickets')))['features']:
        m = re.fullmatch(r'Parking Tickets (20\d\d)', f['properties'].get('title') or '')
        if m and 'Feature' in f['properties']['type']: mis[m[1]] = (f['id'].split('_')[0], f['properties']['url'], str(f['properties']['modified']))
except Exception as e: note('Mississauga:', str(e)[:120])
old = json.load(open(HAVE)) if os.path.exists(HAVE) else {}
src = [f'toronto {y} {v[1]}' for y, v in tor.items()] + ([f'mississauga {max(mis)} {mis[max(mis)][2]}'] if mis else [x for x in old.get('src', []) if x.startswith('mississauga')])
if old.get('src') == src: print('same'); sys.exit()
for y, (u, _) in tor.items(): save(u, y + '.zip'); time.sleep(3)
if mis:
    y = max(mis); item, url, _ = mis[y]; body = None
    for i in range(12):                              # the site prepares one file, then hands it over
        try:
            r = ask(f'https://data.mississauga.ca/api/download/v1/items/{item}/csv?redirect=true&layers=0', 180); d = r.read()
            if r.status == 200 and b'ISSUEDATE' in d[:600].upper(): body = d; break
            note('Mississauga', r.status, d[:150])
        except Exception as e: note('Mississauga', str(e)[:120], getattr(e, 'read', lambda: b'')()[:150])
        time.sleep(15)
    if body is None:                                 # otherwise page by page, one a second, once a year
        out, n = ['VIODESCRIPTION,LOCATIONDESC1,ISSUEDATE,ISSUETIME'], 0
        while True:
            d = json.load(ask(f'{url}/0/query?where=1%3D1&outFields=VIODESCRIPTION,LOCATIONDESC1,ISSUEDATE,ISSUETIME&orderByFields=ObjectId&returnGeometry=false&resultOffset={n}&resultRecordCount=1000&f=json')); fs = d.get('features') or []
            out += [','.join('"' + str(x['attributes'][k] if x['attributes'][k] is not None else '').replace('"', '') + '"' for k in ('VIODESCRIPTION', 'LOCATIONDESC1', 'ISSUEDATE', 'ISSUETIME')) for x in fs]; n += len(fs)
            if not fs or not d.get('exceededTransferLimit'): break
            time.sleep(1)
        body = '\n'.join(out).encode()
    open(f'{OUT}mississauga-{y}.csv', 'wb').write(body)
json.dump(src, open(OUT + 'src.json', 'w')); print('new')
