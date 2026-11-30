"""Check ~/Downloads/zotpdf-<KEY>.pdf: a real PDF, and its first two pages carry the item's title.
    python3 verify_downloads.py   (reads ./zotero.json, refresh it with snapshot_zotero.py first)"""
import glob, json, os, re, subprocess, unicodedata
z = {o['key']: o['fields']['title'] for o in json.load(open('zotero.json'))}
norm = lambda s: re.sub(r'[^a-z0-9 ]', ' ', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
stop = set('the a an of for in on and to with by using from via its as at is are be'.split())
bad = 0
for f in sorted(glob.glob(os.path.expanduser('~/Downloads/zotpdf-*.pdf'))):
    k = os.path.basename(f)[7:-4]
    if open(f, 'rb').read(5) != b'%PDF-': print('NOT A PDF', f); bad += 1; continue
    if k not in z: print('no such item', k); bad += 1; continue
    txt = norm(subprocess.run(['pdftotext', '-l', '2', f, '-'], capture_output=True, text=True).stdout)
    words = [w for w in norm(z[k]).split() if w not in stop and len(w) > 3]
    hit = sum(w in txt for w in words) / max(1, len(words))
    flag = '' if hit >= 0.6 else '   <-- CHECK: title not found on the first pages'
    bad += bool(flag); print(f'{k} {hit:.2f} {z[k][:60]}{flag}')
print('to check:', bad)
