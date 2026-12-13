"""Select bounded siblings by exact shader tuple and prior materialization time."""
from seed import *
from verify_seed import seed_ok
from collections import defaultdict,Counter
ref=ssd/'builds/ee54fe9-street'
base=ssd/'sessoes/s3-rua2'
dest=ssd/'builds/ee54fe9-release'
seed_ok(base)
check(sha(ref/'resident.s3')==read(lab/'evidence/learn-street.json')['sha256'],'reference')
cat={k:h for k,t,h in (row.split() for row in (lab.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines()) if t=='G'}
by=defaultdict(list)
for k,h in cat.items():by[h].append(k)
plan=dict.fromkeys((k,int(q))for k,q in (s.split()for s in (ref/'resident.s3').read_text().splitlines()[1:]))
start=len(plan)
quads={identity(k,True):k for k in (base/'cache/pipelines/quad-pipelines.txt').read_text().splitlines()}
prior=set((base/'cache/pipelines/drawn-pipelines.txt').read_text().splitlines())
for k in sorted(prior):
 if k in quads:plan[quads[k],1]=None
 elif k in cat:plan[k,0]=None
drawn=len(plan)
slow=Counter();slowq=set();proof=[]
for n in ['s3-diag','s3-rua','s3-rua2']:
 for l in (ssd/'sessoes'/n/'logs/play.err').read_text(errors='replace').splitlines():
  m=re.search(r'S3 create key=(\w+) base=(\w+) quad=(\w+) compute=false ahead=false us=(\d+).*ready=true',l)
  if not m:continue
  k,b,q,u=m.groups()
  if int(u)<500000:continue
  check(k in prior or n=='s3-diag' or b in cat,k)
  if n=='s3-rua2':
   check(k in prior,k);proof.append(k)
  if b not in cat:continue
  h=cat[b];slow[h]=max(slow[h],int(u))
  if q=='true':slowq.add(h)
  if b in quads.values():slowq.add(h)
for h,cost in slow.most_common():
 if len(by[h])>8:continue
 for k in sorted(by[h]):
  if len(plan)-drawn>=96:break
  plan[k,0]=None
  if h in slowq and len(plan)-drawn<96:plan[k,1]=None
body=''.join(f'{k} {q}\n' for k,q in plan).encode()
check(len(plan)<=6144 and len(body)<256000,'limit')
meta=dict(start=start,drawn=drawn,expanded=len(plan),families=dict(slow),added=list(plan)[drawn:],verify=proof)
print(start,drawn,len(plan),len(proof))
if __name__=='__main__' and '--write' in sys.argv:
 processcheck()
 mkdir(dest)
 for f,expected in read(ref/'files.json').items():
  if f!='resident.s3':check(copy(ref/f,dest/f)==expected,f)
 (dest/'resident.s3').write_bytes(b'SANT3 '+digest(body).encode()+b'\n'+body)
 put(dest/'files.json',{p.relative_to(dest).as_posix():sha(p)for p in tree(dest)})
 put(lab/'evidence/final-plan.json',meta|dict(sha256=sha(dest/'resident.s3')))
