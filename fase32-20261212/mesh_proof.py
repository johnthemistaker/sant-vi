"""Check dependency-equivalent DXIL after scheduling. Never initializes D3D."""
import re,json,hashlib,subprocess,collections
from pathlib import Path
base=Path(__file__).parent
corpus=base/'issue/mesh-corpus'
dxc=Path('C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe')
def read(p):
 s=subprocess.check_output([dxc,'-dumpbin',p]).decode('utf8')
 p.with_suffix('.dxil.txt').write_text(s,encoding='utf8')
 body=s.split('define void @main() {',1)[1].split('\n}',1)[0]
 return [[line.strip().split(';')[0].strip() for line in b.splitlines() if line.strip() and not line.strip().startswith(';')] for b in re.split(r'\n; <label>:[^\n]*',body)]
def is_load(l):return '@dx.op.rawBufferLoad.' in l
def clean(x):return re.sub(r'\s+',' ',x)
def definition(l):
 m=re.match(r'^%(\d+) = ',l)
 return m[1] if m else None
def check(f):
 t=f.with_name(f.name.replace('.0.dxil','.1.dxil'))
 sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
 old=base.parent/'fase31-20261212/profile-dxil'/f.name.replace('.0.','.')
 assert sha(f)==sha(old),f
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
data={f.name[:16]:check(f) for f in sorted(corpus.glob('*.0.dxil'))}
assert len(data)==6
for k,v in data.items():print(k,v['moves'],v['total_distance'],v['max_distance'])
(base/'evidence/gpu-order.json').write_text(json.dumps(data,indent=2))

