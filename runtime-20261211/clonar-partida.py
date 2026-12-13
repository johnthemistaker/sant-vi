from pathlib import Path
import hashlib,os,shutil,stat,json
src=Path('C:/Sant-VI-dev/comparativo-20261210/vodka-0.5.2')
target=Path('C:/Sant-VI-dev/runtime-20261211/partida')
def regular(p):
 if p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:raise RuntimeError(p)
for root in (src,target.parent):
 for p in [root,*root.parents]:regular(p)
assert not target.exists()
plan=[]
for a,b in [('data-70','data'),('cache','cache')]:
 for root,folders,files in os.walk(src/a):
  root=Path(root);regular(root)
  for name in folders+files:regular(root/name)
  for name in files:
   f=root/name
   plan.append((f,Path(b)/f.relative_to(src/a),f.stat().st_size))
size=sum(x[2] for x in plan)
assert size + len(plan)*4096 + 3*2**30 < shutil.disk_usage(target.parent).free
target.mkdir()
for folder in ['temp','logs']: (target/folder).mkdir()
def clone(item):
 f,rel,n=item
 dest=target/rel
 dest.parent.mkdir(parents=True,exist_ok=True)
 h=hashlib.sha256()
 with f.open('rb') as r,dest.open('xb') as w:
  while buf:=r.read(1024*1024):h.update(buf);w.write(buf)
 with dest.open('rb') as r:
  assert hashlib.file_digest(r,'sha256').digest()==h.digest()
 assert dest.stat().st_size==n and not f.samefile(dest)
 return (rel.as_posix(),h.hexdigest())
import concurrent.futures
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
 data=dict(executor.map(clone,plan))
assert len(data)==len(plan)
assert list((target/'data/7952987A/saves').rglob('manifest'))
(target/'origem.json').write_text(json.dumps(dict(seed=str(src),bytes=size,files=len(plan),inventory=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()),indent=2))
print((target/'origem.json').read_text())
