import hashlib, json, os, stat, sys, zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
private=Path(r'C:\Sant-VI-dev\vodka-20261210')
a=private/'instancias/A-original/cache'
b=private/'instancias/B-sonda/cache'
out=Path(sys.argv[1])
archive=out/'cache-A-exclusivos.zip'
chunk=1<<20
def check(p):
    for q in (p,*p.parents):
        if q.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise RuntimeError(f'reparse: {q}')
def scan(root):
    check(root)
    found={}
    for base, dirs, files in os.walk(root):
        for name in dirs+files:
            p=Path(base)/name
            if p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise RuntimeError(f'reparse: {p}')
        for name in files:
            p=Path(base)/name
            found[p.relative_to(root).as_posix()]=p.stat().st_size
    return found
def digest(stream):
    h=hashlib.sha256()
    for block in iter(lambda: stream.read(chunk), b''):
        h.update(block)
    return h.hexdigest()
def sha(p):
    with p.open('rb') as f:
        return digest(f)
fa,fb=scan(a),scan(b)
change={}
same=0
def compare(item):
    key,size=item
    ha=sha(a/key)
    equal=key in fb and size==fb[key] and ha==sha(b/key)
    mutable=key.startswith('dstorage/') or (key.startswith('pipelines/') and key.count('/')==1)
    backup=None
    if not equal or mutable:
        backup={'sha256':ha,'bytes':size,'exists_in_B':key in fb,'equal_before_consolidation':equal}
    return key,size,equal,backup
items=list(fa.items())
with ThreadPoolExecutor(max_workers=12) as pool:
    for lo in range(0,len(items),4096):
        for key,size,equal,backup in pool.map(compare,items[lo:lo+4096]):
            if equal: same+=size
            if backup is not None: change[key]=backup
        print(f'compared {min(lo+4096,len(items))}/{len(items)}',flush=True)
if same < sum(fa.values())//2:
    raise RuntimeError('A is not mostly redundant')
if change:
    check(out)
    if archive.exists():
        raise RuntimeError('rollback archive already exists')
    tmp=archive.with_suffix('.partial')
    with zipfile.ZipFile(tmp,'x',compression=zipfile.ZIP_STORED) as z:
        for key in change:
            z.write(a/key,key)
    with zipfile.ZipFile(tmp) as z:
        for key, m in change.items():
            with z.open(key) as f:
                if digest(f)!=m['sha256'] or sha(a/key)!=m['sha256']:
                    raise RuntimeError(f'rollback checksum: {key}')
    tmp.replace(archive)
report=dict(a=str(a),b=str(b),files_a=len(fa),files_b=len(fb),a_bytes=sum(fa.values()),
            b_bytes=sum(fb.values()),equal_bytes=same,rollback_bytes=sum(x['bytes'] for x in change.values()),
            rollback_members=change,b_only_count=len(fb.keys()-fa.keys()),b_only_bytes=sum(fb[k] for k in fb.keys()-fa.keys()))
(out/'cache-comparacao.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='rollback_members'}))

