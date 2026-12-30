#!/usr/bin/env python3
"""Stops a bad update before it goes live. python3 -I tools/check.py <output folder> [live manifest.json]"""
import json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = sys.argv[1].rstrip('/') + '/'; bad = []
need = lambda ok, msg: ok or bad.append(msg)
gt = json.load(open(HERE + '/lots/gtha.json', encoding='utf-8'))['lots']; ids = set()
FIELDS = {'id', 'city', 'n', 'addr', 'll', 'form', 'ht', 'cap', 'free', 'hr', 'pay', 'tiers', 'hrs1', 'mx', 'no', 'via', 'note', 'url', 'seen'}
for x in gt:
    w = x.get('id', '?'); need(x.get('id') not in ids, f'{w}: id used twice'); ids.add(x.get('id'))
    for k in ('id', 'city', 'n', 'll', 'form', 'url', 'seen'): need(x.get(k), f'{w}: no {k}')
    need(not set(x) - FIELDS, f'{w}: unknown field {set(x) - FIELDS}')
    need(-80.6 < x['ll'][0] < -78.2 and 42.9 < x['ll'][1] < 44.7, f'{w}: outside the GTHA')
    need(x['form'] in ('surface', 'garage', 'underground'), f'{w}: form'); need(x['url'].startswith('https://'), f'{w}: url')
    for p in x.get('pay', []) + x.get('no', []): need(0 < p['d'] < 128 and 0 <= p['s'] < p['e'] <= 2880, f'{w}: window {p}')
    for p in x.get('pay', []): need(0 < p['hr'] < 40 and (p.get('nomax') or p.get('max')), f'{w}: a price needs hr, and max or nomax')
m = json.load(open(OUT + 'manifest.json')); c = m['counts']; ix = json.load(open(OUT + 'index.json'))
for k, least in (('curbs', 400000), ('greenp', 200), ('other', 1200), ('gtha', 80)): need(c[k] >= least, f'only {c[k]} {k}, expected {least} or more')
for f in m['files']: need(os.path.getsize(OUT + f) > 50, f'{f} is empty'); json.load(open(OUT + f, encoding='utf-8'))
for kind, where in ix.items(): need(all(f'{kind}{n}.json' in m['files'] for n in where.values()), f'{kind} index points at a missing file')
if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
    try: old = json.load(open(sys.argv[2]))['counts']
    except Exception: old = {}
    for k in old: need(c.get(k, 0) >= old[k] * .85, f'{k} fell from {old[k]} to {c.get(k)}')
print('\n'.join('✗ ' + b for b in bad) or f'✓ {c}'); sys.exit(bool(bad))
