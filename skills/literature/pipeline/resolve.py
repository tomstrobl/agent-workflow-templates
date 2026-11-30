"""Resolve every Zotero item (oa_zot.json) and every repo-cited work outside Zotero
(oa_repo.json) in OpenAlex: by DOI, else by title. Cached, so a rerun only asks for new ones."""
import json, re
from oa import by_doi, by_title, save
z = json.load(open('zotero.json')); rc = json.load(open('repo_cited.json'))
oz, orr, weak = {}, {}, []
for o in z:
    f = o['fields']; w = by_doi(f['DOI']) if f.get('DOI') else None; s = 1.0
    if not w:
        w, s = by_title(f['title'], (f.get('date') or '')[:4] or None, o['creators'][0][0] if o['creators'] else None)
    oz[o['key']] = w
    if w and s < 0.9: weak.append((o['key'], f['title'], w['title'], s))
    if not w: print('not in OpenAlex:', o['key'], f['title'][:70])
for i, w in enumerate(rc):
    if w.get('zotero_key') or w.get('merge_zotero_key'): continue
    t = w.get('title') or ''
    if w.get('type') == 'standard' or re.match(r'(RFC|ISO|AES\d|AES |ANSI)', t): orr[str(i)] = None; continue
    r = by_doi(w['doi']) if w.get('doi') else None; s = 1.0
    if not r and t:
        r, s = by_title(t, w.get('year'), w['authors'][0].split(',')[0] if w['authors'] else None)
    orr[str(i)] = r
    if r and s < 0.9: weak.append((f'R:{i}', t, r['title'], s))
save(); json.dump(oz, open('oa_zot.json', 'w')); json.dump(orr, open('oa_repo.json', 'w'))
print(f'{sum(1 for v in oz.values() if v)} of {len(oz)} Zotero items and {sum(1 for v in orr.values() if v)} of {len(orr)} repo-cited works resolved')
for k, a, b, s in weak: print(f'CHECK {k} ({s:.2f}): "{a[:50]}" matched "{b[:50]}"')
