"""Find which vault works each PDF cites, by first author and year in the same line of its
text (and standards by number), for works OpenAlex has no reference list for. -> ./pdf_edges.json"""
import json, os, re, unicodedata
z = json.load(open('zotero.json')); rc = json.load(open('repo_cited.json'))
fold = lambda s: unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
works = [('Z:' + o['key'], o['creators'][0][0] if o['creators'] else None, (o['fields'].get('date') or '')[:4], None) for o in z]
for i, w in enumerate(rc):
    if w.get('zotero_key'): continue
    m = re.match(r'((ISO|AES|RFC|ANSI/CTA)[ -]?[0-9][0-9-]*)', w.get('title') or '')
    works.append((f'R:{i}', w['authors'][0].split(',')[0] if w['authors'] else None, str(w.get('year') or ''), m.group(1) if m else None))
found = set()
for f in os.listdir('fulltext'):
    src = 'Z:' + f[:-3]; txt = fold(open('fulltext/' + f).read()); lines = txt.split('\n')
    for vid, sur, y, std in works:
        if vid == src: continue
        if std:
            if re.search(r'\b' + fold(std).replace(' ', '[ -]?') + r'\b', txt): found.add((src, vid))
            continue
        if not sur or len(y) != 4: continue
        s = fold(sur).split()[-1]
        rx = re.compile(r'\b' + re.escape(s) + r'\b.{0,250}\b' + y + r'[a-z]?\b|\b' + y + r'\b.{0,40}\b' + re.escape(s) + r'\b')
        if any(rx.search(l) for l in lines if s in l): found.add((src, vid))
json.dump(sorted(found), open('pdf_edges.json', 'w')); print(len(found), 'citations found in PDFs')
