"""Validate docs/daily.json before it is published. Every item must carry a link."""
import json, re, sys
from pathlib import Path
d = json.loads((Path(__file__).parent / 'docs' / 'daily.json').read_text(encoding='utf-8'))
bad = []
url = lambda u: isinstance(u, str) and re.match(r'https?://[^\s/]+\.[^\s]+$', u)
day = lambda s: isinstance(s, str) and re.fullmatch(r'\d{4}-\d\d-\d\d', s)
def need(ok, what):
    if not ok: bad.append(what)
need(re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d KST', d.get('updated', '')), 'updated')
for k in ('us', 'cn', 'kr', 'eco', 'vc'):
    m = d[k]
    for f in ('title', 'asof', 'brief'): need(m.get(f), f'{k}.{f}')
    for c in m['cards']: need(len(c) == 6 and (c[2] is None or isinstance(c[2], (int, float))) and url(c[5]) and (c[4] == '' or day(c[4])), f'{k}.cards {c}')
    for n in m['news']: need(len(n) in (4, 5) and url(n[3]), f'{k}.news {n}')
for k, n in (('us', 1), ('cn', 2), ('kr', 1)):
    need(len(d[k].get('issues', [])) == n, f'{k}.issues count')
    for b in d[k].get('issues', []):
        need(b.get('label') and len(b['lines']) == 3, f'{k}.issues lines')
        for l in b['lines']: need(len(l) in (3, 4) and url(l[2]), f'{k}.issues {l}')
for e in d['eco']['events']: need(len(e) == 4 and day(e[0]) and url(e[3]), f'events {e}')
need(d['earn']['items'], 'earn.items empty')
for i in d['earn']['items']: need(len(i) == 5 and day(i[0]) and i[3] in (0, 1) and url(i[4]), f'earn {i}')
need(d['earn']['items'] == sorted(d['earn']['items'], key=lambda i: i[0]), 'earn order')
print('\n'.join(bad) if bad else 'OK'); sys.exit(bool(bad))
