"""Convert each Zotero item's PDF to Markdown in ./fulltext/<KEY>.md (skips ones already done).
Run with the venv's Python (setup_venv.sh makes it; rebuild.sh calls it so)."""
import json, os, pymupdf, pymupdf4llm
from config import ZOTERO_DIR
os.makedirs('fulltext', exist_ok=True)
n = 0
for o in json.load(open('zotero.json')):
    for akey, p in o['pdfs'][:1]:
        dst = f"fulltext/{o['key']}.md"
        if os.path.exists(dst): continue
        src = str(ZOTERO_DIR / 'storage' / akey / (p or '').replace('storage:', ''))
        if not os.path.exists(src): print('missing file', src); continue
        doc = pymupdf.open(src)
        md = pymupdf4llm.to_markdown(doc, show_progress=False)
        open(dst, 'w').write(md); n += 1
        print(o['key'], doc.page_count, 'pages', len(md) // 1000, 'kB', flush=True)
print(n, 'converted')
