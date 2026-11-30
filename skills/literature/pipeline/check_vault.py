"""Check a built vault: every wikilink resolves, and no tag appears but the two the builder writes.
    python3 check_vault.py "<vault root>"   (exit 1 on a failure)"""
import collections, os, re, sys
V = sys.argv[1]
fs = [(d, f) for d, _, x in os.walk(V) if '/.' not in d.replace(V, '') for f in x if f.endswith('.md')]
titles = {f[:-3].lower() for d, f in fs}
bad, tags, ft = collections.Counter(), collections.Counter(), 0
for d, f in fs:
    t = open(os.path.join(d, f)).read()
    body = t.split('---', 2)[-1] if t.startswith('---') else t  # front matter is data, not links
    ft += '## Full text' in body
    for l in re.findall(r'\[\[([^\]|#]+)', body):
        if l.lower() not in titles: bad[l] += 1
    for g in re.findall(r'(?<![\w\\&/#])#([A-Za-z][\w-]*)', body): tags[g] += 1
extra = {k: v for k, v in tags.items() if k not in ('missing', 'inferred')}
print(f'{len(fs)} notes, {ft} with full text, {sum(bad.values())} unresolved links, tags {dict(tags)}')
if bad: print('unresolved:', list(bad)[:10])
if extra: print('unexpected tags (escape them in build_vault.esc):', extra)
sys.exit(1 if bad or extra else 0)
