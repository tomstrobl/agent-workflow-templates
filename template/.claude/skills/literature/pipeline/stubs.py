"""Works outside the vault that two or more vault works cite (-> ./ext2.json) and their
OpenAlex metadata (-> ./oa_stubs.json). These become the #missing notes."""
import collections, json, os
from oa import get, save, SEL
oz = json.load(open('oa_zot.json')); orr = json.load(open('oa_repo.json'))
# One entry per OpenAlex work: a paper that is both a Zotero item and a repo-cited entry must count once.
ws = list({w['id']: w for w in list(oz.values()) + list(orr.values()) if w}.values())
ids = {w['id'] for w in ws}
ext = collections.Counter(r for w in ws for r in set(w.get('referenced_works') or []) if r not in ids)
ext2 = {k: v for k, v in ext.items() if v >= 2}
json.dump(ext2, open('ext2.json', 'w'))
out = json.load(open('oa_stubs.json')) if os.path.exists('oa_stubs.json') else {}
need = [k.split('/')[-1] for k in ext2 if k not in out]
for i in range(0, len(need), 40):
    r = get('https://api.openalex.org/works?per-page=50&select=' + SEL + '&filter=openalex:' + '|'.join(need[i:i + 40]))
    for w in (r or {}).get('results', []): out[w['id']] = w
save(); json.dump(out, open('oa_stubs.json', 'w'))
print(len(ext2), 'works cited by 2+ vault works;', sum(1 for k in ext2 if k in out), 'with metadata')
