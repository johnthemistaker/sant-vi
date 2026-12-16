from pathlib import Path
import re,sys,collections,json,hashlib
tmp=Path('C:/Sant-VI-dev/Next-build')
out=Path(__file__).resolve().parent/'logs'
def parse(name):
 lines=(out/(name+'.txt')).read_text('utf8',errors='replace').splitlines()
 files={}
 for l in lines:
  m=re.match(r'^(.*shaders\.rpf@\S+ .*?)  (validated$|validator: .*)',l)
  if not m:continue
  caption,reason=m.groups()
  key=re.sub('[^A-Za-z0-9]','_',caption)[-100:]+'.dxil'
  assert key not in files,key
  files[key]=reason
 folder=tmp/name/'dxil'
 found={p.name for p in folder.glob('*.dxil')}
 print(name, len(files),len(found),len(files.keys()-found),sum(v!='validated' for v in files.values()))
 assert files and not files.keys()-found
 return files
a=parse('corpus-base')
if len(sys.argv)>1:sys.exit()
b=parse('corpus-final')
assert a==b, (set(a.items())-set(b.items()),set(b.items())-set(a.items()))
def file(name,k):return (tmp/name/'dxil'/k).read_bytes()
same=collections.Counter()
bad=[]
variants=[]
for k,result in a.items():
 x=file('corpus-base',k);y=file('corpus-final',k)
 changed=x!=y
 if result!='validated' and changed:bad.append(k)
 same[k[-7:-5],result=='validated',changed]+=1
 if changed:variants.append((k,len(x),len(y)))
print(same,'changed invalid',bad[:8])
print('changed',len(variants),'bytes',sum(v[1] for v in variants),sum(v[2] for v in variants))
(out/'diferencial-final.json').write_text(json.dumps(dict(groups={str(k):v for k,v in same.items()},bad=bad,changed=len(variants)),indent=2))
assert not bad

