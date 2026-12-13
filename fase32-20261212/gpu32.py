"""Validate that load scheduling is a permutation preserving operands. UMAD is independent."""
import subprocess as sp,json,hashlib
from pathlib import Path
w=Path(__file__).resolve().parent
def git(*args):return sp.check_output(['git','-C',w/'gpu',*args])
rev=git('rev-parse','--short','HEAD').decode().strip()
root=w/'gpu-matrix'/rev/'mesh-corpus'
fixtures=list(sorted(root.glob('*.container')))
assert len(fixtures)==6
report={}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for p in fixtures:
 key=p.stem
 parts={f'u{u}-i{i}':p.with_suffix(f'.u{u}-i{i}.dxil')for u in [0,1]for i in [0,1]}
 assert sha(parts['u0-i0'])==sha(w.parent/'fase31-20261212/profile-dxil'/f'{key}.dxil')
 assert sha(parts['u0-i1'])==sha(w/'issue/mesh-corpus'/f'{key}.1.dxil')
 assert sha(parts['u1-i0'])==sha(w/'mesh-corpus'/f'{key}.1.dxil')
 if key in ('43fc2af1f70920f1','64ea0f3428db6a24','d9fcb8a4425fc59b'):
  assert len({sha(v)for v in parts.values()})==1
 report[key]={tag:dict(sha=sha(q),size=q.stat().st_size) for tag,q in parts.items()}
import re
dxc=Path("C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe")
def read(p):
 s=sp.check_output([dxc,'-dumpbin',p]).decode('utf8')
 p.with_suffix('.dxil.txt').write_text(s,encoding='utf8')
 body=s.split('define void @main() {',1)[1].split('\n}',1)[0]
 return [[line.strip().split(';')[0].strip() for line in b.splitlines() if line.strip() and not line.strip().startswith(';')] for b in re.split(r'\n; <label>:[^\n]*',body)]
def is_load(l):return '@dx.op.rawBufferLoad.' in l
def clean(x):return re.sub(r'\s+',' ',x)
def definition(l):
 m=re.match(r'^%(\d+) = ',l)
 return m[1] if m else None
def check(f,t):
 a,b=map(read,[f,t]); assert len(a)==len(b)
 links={};aligned=[];moves=[]
 for left,right in zip(a,b):
  assert len(left)==len(right)
  for flag in [False,True]:
   source=[(i,q)for i,q in enumerate(left) if is_load(q)==flag]
   target=[(i,q)for i,q in enumerate(right) if is_load(q)==flag]
   for (i,q),(j,r) in zip(source,target,strict=True):
    x,y=definition(q),definition(r)
    assert bool(x)==bool(y)
    if x:links[y]=x
    if flag and i!=j:
     assert 3<=i-j<=12 and 'i8 1, i32' in q
     assert all(not re.search(r'\b(call|store|load|barrier|atomic|phi|br)\b',stmt) for stmt in left[j:i])
     moves.append(i-j)
    aligned.append((q,r))
 assert len(set(links.values()))==len(links)
 for i,(l,r) in enumerate(aligned):
  norm=re.sub(r'%(\d+)\b',lambda m:'%'+links.get(m[1],m[1]),r)
  assert clean(norm)==clean(l),(f,i,l,norm)
 return dict(sha_before=sha(f),sha_after=sha(t),instructions=len(aligned),blocks=len(a),moves=len(moves),max_distance=max(moves,default=0),total_distance=sum(moves),unchanged=sha(f)==sha(t))
for u in (0,1):
 for p in fixtures:
  row=check(p.with_suffix(f'.u{u}-i0.dxil'),p.with_suffix(f'.u{u}-i1.dxil'))
  report[p.stem][f'schedule-u{u}']=row
  if u==0:assert row==json.loads((w/'evidence/gpu-order.json').read_text())[p.stem]
assert not git('status','--porcelain')
(w/'patches/gpu-test-only.patch').write_bytes(git('diff','--binary','9afcaf2','HEAD'))
(w/'evidence/gpu-matrix.json').write_text(json.dumps(report,indent=1))
print('Checked:',len(report)*4,'DXIL variants. Scheduling moves per mesh and pixel:')
for k,v in report.items():print(k,v['schedule-u0']['moves'],v['schedule-u1']['moves'])
