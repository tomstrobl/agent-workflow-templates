"""List the items of a collection that have no PDF, through Zotero's local API (Zotero must be open).
    python3 zotero_missing_pdfs.py [collection] > missing_pdfs.json"""
import json, sys, urllib.request
from config import COLLECTION
coll = sys.argv[1] if len(sys.argv) > 1 else COLLECTION
g = lambda u: json.load(urllib.request.urlopen('http://127.0.0.1:23119/api/users/0/' + u, timeout=60))
try:
    keys = [c['key'] for c in g('collections?limit=200') if c['data']['name'] == coll]
except OSError:
    sys.exit('Zotero is not running: open it and rerun')
if not keys: sys.exit(f'no collection "{coll}" in Zotero')
key = keys[0]
items, start = [], 0
while True:
    page = g(f'collections/{key}/items/top?limit=100&start={start}'); items += page
    if len(page) < 100: break
    start += 100
miss = []
for i in items:
    if not any(c['data'].get('contentType') == 'application/pdf' for c in g(f"items/{i['key']}/children")):
        d = i['data']
        miss.append(dict(key=i['key'], type=d['itemType'], title=d['title'], doi=d.get('DOI', ''), url=d.get('url', ''),
                         first=(d.get('creators') or [{}])[0].get('lastName', ''), year=d.get('date', '')[:4]))
json.dump(miss, sys.stdout, indent=1, ensure_ascii=False)
print(f'\n{len(miss)} of {len(items)} items have no PDF', file=sys.stderr)
