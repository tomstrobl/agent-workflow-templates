"""Write the literature vault (Markdown notes for ZenNotes or Obsidian) from the pipeline's state.

Run from the state directory (the vault's .generator/), after the other steps:
    python3 <pipeline>/build_vault.py "<vault root>"

Reads zotero.json, oa_zot.json, repo_cited.json, oa_repo.json, ext2.json,
oa_stubs.json, pdf_edges.json, topics.json and fulltext/<KEY>.md.
Replaces only the folders it owns (the topic folders in topics.json and the hub
folder), and refuses to if a note in them was edited since the last build, or if
they hold notes before the first build (notes this builder did not write).
"""
import collections, html, json, re, shutil, sys, time, unicodedata
from pathlib import Path

from config import NOTE, PROJECT, REPO
from oa import STANDARD

VAULT = Path(sys.argv[1])
FORCE = '--force' in sys.argv

z = json.load(open('zotero.json')); oz = json.load(open('oa_zot.json'))
rc = json.load(open('repo_cited.json')); orr = json.load(open('oa_repo.json'))
ost = json.load(open('oa_stubs.json')); ext2 = json.load(open('ext2.json'))
pdf_edges = json.load(open('pdf_edges.json')); T = json.load(open('topics.json'))
FOLDERS, HUB, DEFAULT = T['folders'], T['hub_folder'], T['default']
if len(FOLDERS) + 1 > 8:
    print(f'warning: {len(FOLDERS)} topic folders plus the hub is more than the 8 graph colours; regions will share colours')


def rule_topic(title):
    for folder, rx in T['stub_rules']:
        if re.search(rx, title, re.I):
            return folder
    return DEFAULT


def fold(s): return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
def clean_fn(s): return re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|#^\[\]{}]', '', s)).strip().rstrip('.')


def short_title(t):
    t = re.sub(r'\s+', ' ', t).strip(); t = re.split(r'(?<=\w)[:.?] ', t)[0]
    return t[:70].rsplit(' ', 1)[0] + '...' if len(t) > 70 else t


def author_label(fams):
    fams = [f for f in fams if f]
    if not fams: return 'Anon.'
    if len(fams) == 1: return fams[0]
    if len(fams) == 2: return f'{fams[0]} & {fams[1]}'
    return f'{fams[0]} et al.'


def inv_abstract(ii):
    if not ii: return None
    return ' '.join(w for p, w in sorted((p, w) for w, ps in ii.items() for p in ps))


def esc(s):
    # PDF and abstract text must not create wikilinks or tags in the note app.
    s = s.replace('[[', '[\\[')
    return re.sub(r'(?<![\w&/\\])#(?=[\w])', r'\\#', s)


NOTE_PATH = re.compile(r'([\w.][\w./-]*?\.md)')

# --- works -------------------------------------------------------------------
W = {}
unassigned = []
for o in z:
    f = o['fields']; oa = oz.get(o['key'])
    abstract = f.get('abstractNote') or inv_abstract((oa or {}).get('abstract_inverted_index'))
    if abstract and abstract.startswith('HAL is a multi-disciplinary'): abstract = None
    topic = T['zotero'].get(o['key'])
    if not topic:
        topic = rule_topic(f['title']); unassigned.append((o['key'], f['title'][:60], topic))
    notes = [html.unescape(re.sub(r'<[^>]+>', ' ', n)).strip() for n in o['notes']]
    W['Z:' + o['key']] = dict(
        kind='zotero', key=o['key'], title=f['title'], year=(f.get('date') or '')[:4] or None,
        authors=[c[0] + (', ' + c[1] if c[1] else '') for c in o['creators']], fams=[c[0] for c in o['creators']],
        venue=f.get('publicationTitle') or f.get('proceedingsTitle') or f.get('bookTitle') or f.get('publisher')
        or f.get('university') or f.get('institution') or f.get('repository'),
        doi=f.get('DOI'), url=f.get('url'), abstract=abstract, oa=oa, topic=topic, what_for=[],
        # A note "Cited in <project>: docs/literature/x.md, ..." names the repo documents that use it.
        cited_in={p for n in notes if NOTE in n for p in NOTE_PATH.findall(n.split(NOTE, 1)[1])
                  if (REPO / p).exists()},
        znotes=notes, confidence='explicit', pdf=bool(o['pdfs']))

zoa = {w['oa']['id']: v for v, w in W.items() if w.get('oa')}
zdoi = {(w['doi'] or '').lower(): v for v, w in W.items() if w.get('doi')}
merged_to = {}
for i, w in enumerate(rc):
    o = orr.get(str(i))
    target = None
    if w.get('zotero_key'): target = 'Z:' + w['zotero_key']
    elif w.get('merge_zotero_key'): target = 'Z:' + w['merge_zotero_key']
    elif w.get('merge_doi'): target = zdoi.get(w['merge_doi'].lower())
    elif w.get('doi') and w['doi'].lower() in zdoi: target = zdoi[w['doi'].lower()]
    elif o and o['id'] in zoa: target = zoa[o['id']]
    if target and target in W:
        W[target]['cited_in'].update(w['cited_in']); W[target]['what_for'].append(w['what_for'])
        merged_to[f'R:{i}'] = target
        continue
    W[f'R:{i}'] = dict(
        kind='repo', title=w['title'] or (o or {}).get('title') or '?', year=str(w['year']) if w['year'] else None,
        authors=w['authors'], fams=[a.split(',')[0] for a in w['authors']], venue=w.get('venue'),
        doi=w.get('doi') or ((o or {}).get('doi') or '').replace('https://doi.org/', '') or None, url=None,
        abstract=inv_abstract((o or {}).get('abstract_inverted_index')), oa=o,
        topic=w.get('topic') or rule_topic(w['title'] or ''), what_for=[w['what_for']], cited_in=set(w['cited_in']),
        znotes=[], confidence=w.get('confidence', 'explicit'), pdf=False)

oa2v = {w['oa']['id']: v for v, w in W.items() if w.get('oa')}
for k in ext2:
    s = ost.get(k)
    if k in oa2v or not s or not s.get('title'):
        continue
    venue = ((s.get('primary_location') or {}).get('source') or {}).get('display_name') or ''
    if s['title'].strip().lower() == venue.strip().lower():
        continue  # OpenAlex lists a journal or proceedings volume as a work; it is a venue, not a paper
    if s['title'].isupper(): s['title'] = s['title'].capitalize()
    v = 'S:' + k.split('/')[-1]
    W[v] = dict(
        kind='stub', title=s['title'], year=str(s.get('publication_year') or '') or None,
        authors=[(a.get('author') or {}).get('display_name', '') for a in s.get('authorships', [])],
        fams=[(a.get('author') or {}).get('display_name', '').split(' ')[-1] for a in s.get('authorships', [])],
        venue=((s.get('primary_location') or {}).get('source') or {}).get('display_name'),
        doi=(s.get('doi') or '').replace('https://doi.org/', '') or None, url=None,
        abstract=inv_abstract(s.get('abstract_inverted_index')), oa=s, topic=rule_topic(s['title']),
        what_for=[], cited_in=set(), znotes=[], confidence='explicit', pdf=False)
    oa2v[k] = v

# --- citation edges (citing -> cited) ------------------------------------------
E = collections.defaultdict(set)
for v, w in W.items():
    if w['kind'] == 'stub' or not w.get('oa'): continue
    for r in w['oa'].get('referenced_works') or []:
        if r in oa2v and oa2v[r] != v: E[(v, oa2v[r])].add('OpenAlex')
for a, b in pdf_edges:
    a, b = merged_to.get(a, a), merged_to.get(b, b)
    if a in W and b in W and a != b: E[(a, b)].add('PDF')
cites = collections.defaultdict(list); citedby = collections.defaultdict(list)
for (a, b), src in E.items(): cites[a].append((b, src)); citedby[b].append((a, src))

# --- note names (the title is the filename; wikilinks resolve by it) -----------
names, used = {}, set()
for v, w in W.items():
    m = STANDARD.match(w['title'])
    if m:  # a standard is named by its number: "ISO 3382-1 (2009) Measurement of ..."
        rest = w['title'][m.end():].lstrip(' :-')
        n = f"{m.group(1).replace('/', '-')} ({w['year'] or 'n.d.'}) {short_title(rest)}"
    else:
        n = f"{author_label(w['fams'])} ({w['year'] or 'n.d.'}) {short_title(w['title'])}"
    n = base = clean_fn(n); j = 2
    while n.lower() in used: n = f'{base} ({j})'; j += 1
    used.add(n.lower()); names[v] = n


def hubname(p):
    """A repo document's hub note name: `repo - literature-topic` for docs/literature/topic.md."""
    for a, b in (('.claude/backlog/closed/', 'backlog-'), ('.claude/backlog/backlog.md', 'backlog'),
                 ('.claude/ideas/items/', 'idea-'), ('docs/', '')):
        p = p.replace(a, b)
    return clean_fn('repo - ' + p.replace('.md', '').replace('/', '-'))


docs = collections.defaultdict(list)
for v, w in W.items():
    for d in w['cited_in']: docs[d].append(v)


def doc_heading(d):
    try:
        for l in open(REPO / d):
            if l.startswith('# '): return l[2:].strip()
            m = re.match(r'description:\s*(.*)', l)
            if m: return m.group(1).strip()[:200]
    except OSError: pass
    return ''


def yaml_s(x): return json.dumps(x, ensure_ascii=False)


# --- guard: never overwrite a note the author edited ------------------------------
owned = [VAULT / f for f in FOLDERS + [HUB]]
stamp = Path('last_build')
if not stamp.exists() and not FORCE:
    # No build was made yet, so every note in these folders is somebody's own.
    foreign = [p for d in owned if d.exists() for p in d.rglob('*.md')]
    if foreign:
        sys.exit('refusing to build: these folders already hold notes this builder did not write, and a build replaces\n'
                 'the folders whole (move the notes out, rename the topics in topics.json, or pass --force to delete them):\n  ' +
                 '\n  '.join(str(p.relative_to(VAULT)) for p in foreign[:20]))
if stamp.exists() and not FORCE:
    t0 = stamp.stat().st_mtime
    edited = [p for d in owned if d.exists() for p in d.rglob('*.md') if p.stat().st_mtime > t0 + 2]
    if edited:
        sys.exit('refusing to rebuild: notes edited since the last build (keep them, then pass --force):\n  ' +
                 '\n  '.join(str(p.relative_to(VAULT)) for p in edited[:20]))
for d in VAULT.iterdir():
    if d.is_dir() and not d.name.startswith('.') and d.name not in ('archive', 'quick', 'trash', 'inbox') \
            and d.name not in FOLDERS + [HUB] and any(d.rglob('*.md')):
        print(f'note: folder "{d.name}" is not in topics.json and was left alone (a renamed topic leaves its old folder behind)')
for d in owned:
    if d.exists(): shutil.rmtree(d)

# --- paper notes ------------------------------------------------------------------
stats = {}
for v, w in W.items():
    oa = w.get('oa') or {}
    nin, nout, nrepo = len(citedby[v]), len(cites[v]), len(w['cited_in'])
    stats[v] = (nin, nout, nrepo, oa.get('cited_by_count'))
    fm = ['---', f'title: {yaml_s(w["title"])}', f'authors: {yaml_s(w["authors"])}', f'year: {w["year"] or "null"}',
          f'topic: {yaml_s(w["topic"])}',
          f'status: {dict(zotero="in Zotero", repo="cited in repo, not in Zotero", stub="missing - cited by vault papers")[w["kind"]]}',
          f'cited_by_in_vault: {nin}', f'cites_in_vault: {nout}', f'used_in_repo_docs: {nrepo}',
          f'cited_worldwide_openalex: {oa.get("cited_by_count", "null") if oa else "null"}']
    if w['doi']: fm.append(f'doi: {yaml_s(w["doi"])}')
    if oa: fm.append(f'openalex: {oa["id"]}')
    if w['kind'] == 'zotero': fm.append(f'zotero: zotero://select/library/items/{w["key"]}')
    fm.append('---')
    b = [f'# {esc(w["title"])}', '']
    line = f'**{esc(", ".join(w["authors"][:8]) + (" et al." if len(w["authors"]) > 8 else ""))}** ({w["year"] or "n.d."})'
    if w['venue']: line += f'. *{esc(w["venue"])}*'
    b.append(line + '.')
    links = []
    if w['doi']: links.append(f'[DOI {w["doi"]}](https://doi.org/{w["doi"]})')
    elif w.get('url'): links.append(f'[Link]({w["url"]})')
    if w['kind'] == 'zotero': links.append(f'[Open in Zotero](zotero://select/library/items/{w["key"]})')
    if oa: links.append(f'[OpenAlex]({oa["id"]})')
    if links: b.append(' · '.join(links))
    b.append('')
    tags = (['#missing'] if w['kind'] == 'stub' else []) + (['#inferred'] if w['confidence'] == 'inferred' else [])
    status = {'zotero': 'In your Zotero library' + (' - full text below.' if w['pdf'] else ', no PDF attached.'),
              'repo': f'Cited in the {PROJECT} repo, not in Zotero.',
              'stub': 'Not in Zotero and not cited by the repo, but cited by %d papers in this vault.' % nin}[w['kind']]
    if w['confidence'] == 'inferred':
        status += ' The repo names the idea or person, not this publication: the match to this work is inferred.'
    b += [f'> {status} ' + ' '.join(tags), '',
          '| Cited by vault papers | Cites vault papers | Used in repo docs | Cited worldwide (OpenAlex) |', '|---|---|---|---|',
          f'| {nin} | {nout} | {nrepo} | {oa.get("cited_by_count", "-") if oa else "-"} |', '']
    if w['abstract']: b += ['## Abstract', '', esc(re.sub(r'\s+', ' ', w['abstract']).strip()), '']
    wf = [x for x in w['what_for'] if x]
    if wf or w['znotes']:
        b += [f'## Role in {PROJECT}', ''] + [f'- {esc(x)}' for x in wf] + [f'- Zotero note: {esc(x)}' for x in w['znotes'] if x] + ['']

    def lst(title, items):
        if not items: return []
        return [f'## {title}', ''] + [
            f'- [[{names[t]}]]' + (' (found in the PDF\'s references)' if src == {'PDF'} else '')
            for t, src in sorted(items, key=lambda item: names[item[0]])] + ['']
    b += lst('Cites', cites[v]) + lst('Cited by', citedby[v])
    if w['cited_in']:
        b += [f'## Used in {PROJECT}', ''] + [f'- [[{hubname(d)}]]' for d in sorted(w['cited_in'])] + ['']
    ftp = Path('fulltext') / f'{w.get("key")}.md'
    if w['kind'] == 'zotero' and w['pdf'] and ftp.exists() and len(ftp.read_text().strip()) > 200:
        ft = re.sub(r'^(#{1,4}) ', lambda m: '#' * min(6, len(m.group(1)) + 2) + ' ', ftp.read_text(), flags=re.M)
        ft = '\n'.join(l if re.match(r'#{3,6} ', l) else esc(l) for l in ft.split('\n'))
        b += ['## Full text', '', '> Converted from the PDF with pymupdf4llm. Figures are omitted, and equations and tables may be garbled: check against the PDF.', '', ft]
    (VAULT / w['topic']).mkdir(parents=True, exist_ok=True)
    (VAULT / w['topic'] / (names[v] + '.md')).write_text('\n'.join(fm) + '\n\n' + '\n'.join(b) + '\n')

# --- repo document hubs -------------------------------------------------------------
(VAULT / HUB).mkdir(parents=True, exist_ok=True)
for d, vs in docs.items():
    h = doc_heading(d)
    b = ['---', f'repo_path: {yaml_s(d)}', f'works_cited: {len(vs)}', '---', '', f'# {hubname(d)}', '',
         f'`{d}` in {PROJECT}' + (f': *{esc(h)}*' if h else '') + '.', '',
         f'A hub for the repo, not a paper: every link below is a work this document cites, so a paper\'s link to this note means "{PROJECT} uses it here".',
         '', '## Works cited', '']
    by = collections.defaultdict(list)
    for v in vs: by[W[v]['topic']].append(v)
    for t in sorted(by):
        b += [f'### {t}', ''] + [f'- [[{names[v]}]]' for v in sorted(by[t], key=lambda v: names[v])] + ['']
    (VAULT / HUB / (hubname(d) + '.md')).write_text('\n'.join(b))

# --- the read-me, with the rankings as plain text (links would distort the map) ---------
counts = collections.Counter(w['kind'] for w in W.values())
L = ['---', 'title: "How to read this vault"', '---', '', '# How to read this vault', '',
     f'The literature behind {PROJECT}: {counts["zotero"]} items from the Zotero collection, {counts["repo"]} works the repo cites that are not in Zotero, and {counts["stub"]} works neither has that two or more of these papers cite (tagged missing).',
     f'Generated on {time.strftime("%Y-%m-%d")} from Zotero, the repo docs and OpenAlex by the `literature` skill in {PROJECT}; do not edit generated notes, they are rewritten.', '',
     '## What a dot means in the graph', '',
     f'Each colour is a topic folder, and the `{HUB}` folder holds one hub note per repo document, listing the works that document cites.',
     'A dot grows with its number of links, and the graph counts a link at both ends.',
     'So a paper grows when vault papers cite it, when it cites vault papers, and when a repo document uses it.',
     'Old classics only grow from being cited.',
     'A recent paper with a long reference list also grows from what it cites, so read its numbers before calling it central.',
     'Every note carries the separate counts as properties, and in a table at its top: cited by vault papers, cites vault papers, used in repo docs, and cited worldwide (OpenAlex).', '',
     '## Where the links come from', '',
     '- Cites / Cited by: reference lists from OpenAlex, plus the reference sections of the PDFs for works OpenAlex has no list for (books, theses, conference papers). Only works in this vault are linked.',
     f'- Used in {PROJECT}: which repo documents cite the work. Where the repo names an idea or a person rather than a publication, the note says the match is inferred.', '',
     '## Most cited inside the vault', '',
     'Plain text on purpose: links here would add a link to every paper and distort the map.', '',
     '| Work | Topic | Cited by vault papers | Used in repo docs | Cited worldwide |', '|---|---|---|---|---|']
for v in sorted(W, key=lambda v: (-stats[v][0], -stats[v][2], names[v]))[:40]:
    a, _, c, d = stats[v]; L.append(f'| {names[v]} | {W[v]["topic"]} | {a} | {c} | {d if d is not None else "-"} |')
L += ['', '## Most used by the repo', '', '| Work | Repo docs citing it | Cited by vault papers |', '|---|---|---|']
for v in sorted(W, key=lambda v: (-stats[v][2], -stats[v][0]))[:25]:
    L.append(f'| {names[v]} | {stats[v][2]} | {stats[v][0]} |')
(VAULT / HUB / 'How to read this vault.md').write_text('\n'.join(L) + '\n')

stamp.write_text(time.strftime('%Y-%m-%d %H:%M:%S'))
print('works', len(W), dict(counts), 'hubs', len(docs), 'edges', len(E))
print(dict(collections.Counter(w['topic'] for w in W.values())))
for k, t, topic in unassigned:
    print(f'unassigned Zotero item {k} "{t}" placed by rule in "{topic}": add it to topics.json')
