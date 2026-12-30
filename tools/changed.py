#!/usr/bin/env python3
"""Prints changed=yes or changed=no for the workflow, and warns when ParkFreeTO's street rules are getting old."""
import datetime, json, os, sys
new = json.load(open(sys.argv[1].rstrip('/') + '/manifest.json'))
try: old = json.load(open(sys.argv[2]))
except Exception: old = {}
print('changed=' + ('no' if new['files'] == old.get('files') else 'yes'))
days = (datetime.date.today() - datetime.date.fromisoformat(new['rules'])).days
if days > 21: print(f"::warning::ParkFreeTO last rebuilt its street rules {days} days ago ({new['rules']})", file=sys.stderr)
