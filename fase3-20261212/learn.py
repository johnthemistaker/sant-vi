"""Augment only program identities. Do not combine driver blob directories, saves or file caches."""
from seed import *
from verify_seed import seed_ok
processcheck()
tag='ee54fe9'
src=ssd/'builds'/tag
dest=ssd/'builds'/(tag+'-opt')
known={row.split()[0]for row in (lab.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines()}
orders=(src/'resident.s3').read_text().splitlines()[1:]
plan=dict.fromkeys((k,int(q))for k,q in (x.split()for x in orders))
counts={'original':len(plan)}
seen=set()
for n in ('sant-control-02','sant-control-warm'):
 b=(ssd/'sessoes'/n/'logs/costs.s25').read_bytes()
 h,body=b.split(b'\n',1);check(digest(body)==h.decode().split()[2],n)
 for row in body.decode().splitlines():
  k,q,frame,*v=row.split()
  if int(frame)<2**60 and k in known:plan[(k,int(q))]=None
 counts[n]=len(plan)
for n in ('s3-cold32','s3-tiled','s3-plain','s3-64','s3-128','s3-direct','s3-detile','s3-compact','s3-40','s3-diag'):
 p=ssd/'sessoes'/n
 seed_ok(p) if (p/'cache').is_dir() else check((lab/'diff-cache'/n/'fim.json').is_file(),n)
 cfg=read(p/'logs/config.json')
 check(cfg['sha256']==sha(src/'bin/vodka.exe') or n=='s3-cold32',n)
 def lines(file):
  file=Path('cache')/'pipelines'/file
  path=p/file if (p/file).exists() else lab/'diff-cache'/n/file
  if not path.exists():path=ssd/'sessoes/s3-cold32'/file
  return set(path.read_text().splitlines())
 quads={identity(k,True):k for k in lines('quad-pipelines.txt')}
 for key in sorted(lines('drawn-pipelines.txt')):
  if key in quads:plan[(quads[key],1)]=None
  elif key in known:plan[(key,0)]=None
  else:seen.add(key)
 counts[n]=len(plan)
check(len(plan)<=6144,'plan')
body=''.join(f'{k} {q}\n' for k,q in plan).encode()
image=b'SANT3 '+digest(body).encode()+b'\n'+body
mkdir(dest)
for file,expected in read(src/'files.json').items():
 if file!='resident.s3':check(copy(src/file,dest/file)==expected,file)
(dest/'resident.s3').write_bytes(image)
put(dest/'files.json',{p.relative_to(dest).as_posix():sha(p) for p in tree(dest)})
put(lab/'evidence/learn.json',dict(cumulative=counts,not_in_index=len(seen),resident_sha256=sha(dest/'resident.s3')))
print(counts,len(seen),flush=True)
