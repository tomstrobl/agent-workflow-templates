"""Attach ~/Downloads/zotpdf-<KEY>.pdf to Zotero item <KEY> with zotero-cli, skipping items that
already have a PDF. Needs Zotero 10 open and zotero-cli's local write key.
    python3 attach_zotpdfs.py   (run verify_downloads.py first: this attaches whatever is there)"""
import glob, json, os, subprocess, sys, urllib.error, urllib.request
API = 'http://127.0.0.1:23119/api/users/0/'
out = {'attached': [], 'skipped': [], 'missing item': [], 'failed': []}
for path in sorted(glob.glob(os.path.expanduser('~/Downloads/zotpdf-*.pdf'))):
    key = os.path.basename(path)[7:-4]
    try:
        children = json.load(urllib.request.urlopen(API + f'items/{key}/children', timeout=60))
    except urllib.error.HTTPError as e:
        if e.code != 404: raise
        out['missing item'].append(key); continue
    except OSError:
        sys.exit('Zotero is not running: open it and rerun')
    if any(c['data'].get('contentType') == 'application/pdf' for c in children):
        out['skipped'].append(key); continue
    r = subprocess.run(['zotero-cli', '--json', 'attach', key, '--file', path], capture_output=True, text=True)
    try: ok = json.loads(r.stdout).get('ok') and not json.loads(r.stdout)['data']['text'].startswith('Error')
    except (ValueError, KeyError): ok = False
    out['attached' if ok else 'failed'].append(key)
    if not ok: print('FAILED', key, r.stdout.strip() or r.stderr.strip())
print(', '.join(f'{k} {len(v)}' for k, v in out.items()))
sys.exit(1 if out['failed'] or out['missing item'] else 0)
