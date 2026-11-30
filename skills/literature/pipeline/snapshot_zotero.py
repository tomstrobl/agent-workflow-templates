"""Snapshot the Zotero database and export one collection to ./zotero.json.

Zotero holds its database under an exclusive lock and keeps recent writes in the
write-ahead file, so a SQLite backup of the live file hangs and a copy of the main
file alone is stale: copy both files, then read the copy. Works with Zotero closed.
    python3 snapshot_zotero.py [collection name]   (default: literature.zotero_collection)
"""
import json, os, shutil, sqlite3, sys
from config import COLLECTION, ZOTERO_DIR
coll = sys.argv[1] if len(sys.argv) > 1 else COLLECTION
src = str(ZOTERO_DIR / 'zotero.sqlite')
if not os.path.exists(src): sys.exit(f'no Zotero database at {src} (set literature.zotero_dir)')
os.makedirs('zotero_snapshot', exist_ok=True)
for suffix in ('', '-wal'):
    if os.path.exists(src + suffix): shutil.copy(src + suffix, 'zotero_snapshot/z.sqlite' + suffix)
    elif os.path.exists('zotero_snapshot/z.sqlite' + suffix): os.remove('zotero_snapshot/z.sqlite' + suffix)
db = sqlite3.connect('zotero_snapshot/z.sqlite')
q = lambda s, *a: db.execute(s, a).fetchall()
if not q('select 1 from collections where collectionName=?', coll):
    sys.exit(f'no collection "{coll}" in Zotero: create it there, or set literature.zotero_collection')
items = q("""select i.itemID, i.key, it.typeName from collections c join collectionItems ci using(collectionID)
             join items i using(itemID) join itemTypes it using(itemTypeID)
             where c.collectionName=? and i.itemID not in (select itemID from deletedItems)""", coll)
out = []
for iid, key, typ in items:
    if typ in ('note', 'attachment', 'annotation'): continue
    f = dict(q("select fi.fieldName, v.value from itemData d join fields fi using(fieldID) join itemDataValues v using(valueID) where d.itemID=?", iid))
    cr = q("select c.lastName, c.firstName, ct.creatorType from itemCreators ic join creators c using(creatorID) join creatorTypes ct using(creatorTypeID) where ic.itemID=? order by ic.orderIndex", iid)
    notes = [n for (n,) in q("select note from itemNotes where parentItemID=?", iid)]
    tags = [t for (t,) in q("select t.name from itemTags x join tags t using(tagID) where x.itemID=?", iid)]
    pdfs = q("select i2.key, a.path from itemAttachments a join items i2 on i2.itemID=a.itemID where a.parentItemID=? and a.contentType='application/pdf' and i2.itemID not in (select itemID from deletedItems)", iid)
    out.append(dict(id=iid, key=key, type=typ, fields=f, creators=cr, notes=notes, tags=tags, pdfs=pdfs))
json.dump(out, open('zotero.json', 'w'), indent=1, ensure_ascii=False)
print(f'{len(out)} items in "{coll}", {sum(1 for o in out if o["pdfs"])} with a PDF')
