"""OpenAlex and Crossref lookups, cached in ./oa_cache.json (the state directory).

A generic User-Agent and no e-mail address: nothing about the user leaves the machine
but the DOIs and titles being looked up.
"""
import difflib, json, os, re, time, urllib.error, urllib.parse, urllib.request

UA = {'User-Agent': 'literature-graph-builder/1.0'}
CACHE = 'oa_cache.json'
cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
failed = []  # lookups that got no answer this run
SEL = 'id,doi,title,display_name,publication_year,cited_by_count,referenced_works,authorships,primary_location,type,abstract_inverted_index'


def get(url):
    """The JSON at `url`, or None. Only an answer is cached: a record, or a 404 (the work is not there).
    A lookup that failed (no network, a rate limit, a server error) returns None uncached, so the next run asks again."""
    if url in cache: return cache[url]
    for i in range(4):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                time.sleep(2 * (i + 1)); continue
            r = None
        except Exception:
            time.sleep(2 * (i + 1)); continue
        cache[url] = r; time.sleep(0.12)
        return r
    failed.append(url)
    return None


def save():
    json.dump(cache, open(CACHE, 'w'))
    if failed: print(f'warning: {len(failed)} lookups got no answer (network, rate limit); they are not cached, so run again')
def norm(t): return re.sub(r'[^a-z0-9 ]', '', (t or '').lower().replace('-', ' '))
def sim(a, b): return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def by_doi(doi): return get('https://api.openalex.org/works/doi:' + urllib.parse.quote(doi.lower()) + '?select=' + SEL)


def by_title(title, year=None, author=None):
    """Best OpenAlex match by title, penalised for a year more than 2 off and a missing author.
    Accepted at 0.8; read every match under 0.9 by eye before trusting it."""
    r = get('https://api.openalex.org/works?per-page=10&select=' + SEL + '&search=' + urllib.parse.quote(re.sub(r'[:,"?]', ' ', title)))
    best, bs = None, 0
    for w in (r or {}).get('results', []):
        s = sim(title, w.get('title') or '')
        if year and w.get('publication_year') and abs(w['publication_year'] - int(year)) > 2: s -= 0.3
        if author and author.lower() not in json.dumps(w.get('authorships', [])).lower(): s -= 0.15
        if s > bs: bs, best = s, w
    return (best, bs) if bs >= 0.8 else (None, bs)


def crossref(doi):
    r = get('https://api.crossref.org/works/' + urllib.parse.quote(doi))
    return (r or {}).get('message', {})


def crossref_search(q, rows=3):
    r = get('https://api.crossref.org/works?rows=%d&query.bibliographic=%s' % (rows, urllib.parse.quote(q)))
    return (r or {}).get('message', {}).get('items', [])


# A standard, named by its body and number ("ISO 3382-1", "RFC 9110", "IEEE Std 754-2019"). Standards are
# mostly not in OpenAlex, so they are not looked up, and a PDF cites them by number rather than by author.
STANDARD = re.compile(r'((?:ISO/IEC|ISO|IEC|IEEE Std|IEEE|RFC|ANSI(?:/[A-Z]+)?|ITU-[RT] [A-Z]|ASTM|DIN EN|DIN|EN|BS|NIST SP|ETSI|AES)'
                      r'[ -]?[0-9][0-9.-]*)')


def inv_abstract(ii):
    if not ii: return ''
    return ' '.join(w for p, w in sorted((p, w) for w, ps in ii.items() for p in ps))
