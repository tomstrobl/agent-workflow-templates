"""Add candidate works to a Zotero collection with zotero-cli, then record each item's vault topic.

    python3 zotero_add.py candidates.json [--collection <name>] [--dry-run]   (default: literature.zotero_collection)

candidates.json is a list of objects:
  {"doi": "10.1121/...",            # preferred; metadata then comes from Crossref
   "title": "...", "authors": ["Given Family", ...], "year": 2024,   # needed when there is no DOI
   "itemType": "conferencePaper", "venue": "Proceedings of ...", "url": "...", "abstract": "...",
   "topic": "General",                     # a folder in topics.json
   "cited_in": "docs/literature/topic.md", # the repo document that cites it
   "tag": "topic-slug"}                    # one tag for the run
Run from the state directory (topics.json is updated there). Needs Zotero 10 open and
zotero-cli's local write key (`zotero-mcp authorize-local`, once per machine).
A work already in the library is reused: filed into the collection and given the tag, never
duplicated. An open-access PDF is attached when one is found; the rest come afterwards (see the skill).
"""
import json, os, re, subprocess, sys, tempfile, time, urllib.request
from oa import by_doi, save
from config import COLLECTION, NOTE

args = sys.argv[1:]
cands = json.load(open(args[0]))
coll = args[args.index('--collection') + 1] if '--collection' in args else COLLECTION
dry = '--dry-run' in args
API = 'http://127.0.0.1:23119/api/users/0/'
KEY = re.compile(r'Item key: `([A-Z0-9]{8})`')
PDF = re.compile(r'^PDF: (.*)$', re.M)


def local(path): return json.load(urllib.request.urlopen(API + path, timeout=60))


def cli(*a):
    """Run zotero-cli with a JSON envelope; return its text, or stop with its error."""
    r = subprocess.run(['zotero-cli', '--json', *a], capture_output=True, text=True)
    try: env = json.loads(r.stdout)
    except ValueError: sys.exit(f'zotero-cli {" ".join(a[:2])}: no JSON on stdout\n{r.stdout}\n{r.stderr}')
    if not env.get('ok'): sys.exit(f'zotero-cli {" ".join(a[:2])}: {env.get("error", {}).get("message")}')
    return env['data']['text']


CSL = {'journalArticle': 'article-journal', 'conferencePaper': 'paper-conference', 'book': 'book',
       'bookSection': 'chapter', 'dataset': 'dataset', 'preprint': 'article', 'report': 'report', 'thesis': 'thesis'}


def csl(c):
    """A CSL-JSON record for a work with no DOI, from the candidate's own fields."""
    def name(n):
        if ',' in n: family, given = [x.strip() for x in n.split(',', 1)]
        else: parts = n.split(); given, family = ' '.join(parts[:-1]), parts[-1]
        return {'family': family, 'given': given}
    r = {'type': CSL.get(c.get('itemType'), 'article-journal'), 'title': c['title'],
         'author': [name(n) for n in c.get('authors', [])], 'container-title': c.get('venue'),
         'URL': c.get('url'), 'abstract': c.get('abstract'),
         'issued': {'date-parts': [[int(c['year'])]]} if c.get('year') else None}
    return [{k: v for k, v in r.items() if v not in (None, '', [])}]


try:
    coll_key = {c['data']['name']: c['key'] for c in local('collections?limit=200')}.get(coll)
except OSError:
    sys.exit('Zotero is not running: open it and rerun')
if not coll_key:
    sys.exit(f'no collection "{coll}" in Zotero')
for c in cands:
    if not c.get('doi') and not c.get('title'): sys.exit(f'a candidate with no DOI needs a title: {c}')

# What the library holds, by DOI and by title. zotero-cli's own --if-exists finds a DOI it knows,
# but `add csl-json` adds a second copy of a work with no DOI, so known works are filed here instead.
by_key_doi, by_key_title, start = {}, {}, 0
norm = lambda t: re.sub(r'\W', '', (t or '').lower())
while True:
    page = local(f'items/top?limit=100&start={start}')
    for i in page:
        if i['data'].get('DOI'): by_key_doi.setdefault(i['data']['DOI'].lower(), i['key'])
        by_key_title.setdefault(norm(i['data'].get('title')), i['key'])
    if len(page) < 100: break
    start += 100


def add(c, doi):
    """Add a new work; return its key and what became of its PDF."""
    common = ['-c', coll_key, '--if-exists', 'file'] + (['--tags', c['tag']] if c.get('tag') else [])
    arxiv = re.match(r'10\.48550/arxiv\.(.+)', doi)
    if arxiv:  # a DataCite DOI, which `add doi` (Crossref only) cannot find; the arXiv path can
        text = cli('add', 'url', 'https://arxiv.org/abs/' + arxiv.group(1), *common)
    elif doi:
        text = cli('add', 'doi', doi, *common)
        if text.startswith('DOI not found on CrossRef'):  # another DataCite DOI (Zenodo, a dataset)
            text = cli('add', 'url', 'https://doi.org/' + doi, *common)
    else:
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f: json.dump(csl(c), f)
        try: text = cli('add', 'csl-json', '--file', f.name, *common)
        finally: os.remove(f.name)
    m = KEY.search(text)
    if not m: sys.exit(f'zotero-cli named no item for "{c.get("title") or doi}":\n{text}')
    pdf = PDF.search(text)
    return m.group(1), pdf.group(1) if pdf else 'no PDF attached'


T = json.load(open('topics.json'))
for c in cands:
    doi = (c.get('doi') or '').lower()
    title = c.get('title') or (by_doi(doi) or {}).get('title') or doi
    key = by_key_doi.get(doi) if doi else None
    key = key or by_key_title.get(norm(title))
    print(f"{f'in the library as {key}, to be filed' if key else 'add'}: {title[:70]}")
    if dry: continue
    if key:
        cli('collections', 'manage', '--item-keys', key, '--add-to', coll_key)
        if c.get('tag'): cli('edit', key, '--add-tags', c['tag'])
    else:
        key, pdf = add(c, doi)
        print(f'  {key}: {pdf}')
    if doi and not local(f'items/{key}')['data'].get('DOI'):  # the arXiv path keeps the ID in Extra only
        cli('edit', key, '--doi', doi)
    if c.get('cited_in'):
        notes = [ch['data'].get('note', '') for ch in local(f'items/{key}/children') if ch['data']['itemType'] == 'note']
        if not any(NOTE in n and c['cited_in'] in n for n in notes):
            cli('notes', 'create', '--item-key', key, '--title', NOTE[len('Cited in '):],  # empty gives "CLI Note"
                '--text', f"<p>{NOTE}: {c['cited_in']} (added {time.strftime('%Y-%m-%d')})</p>")
    if c.get('topic'):
        if c['topic'] not in T['folders']: print(f'  topic "{c["topic"]}" is not a folder in topics.json; {key} left to the rules')
        else: T['zotero'].setdefault(key, c['topic'])
    json.dump(T, open('topics.json', 'w'), indent=1, ensure_ascii=False)
save()
