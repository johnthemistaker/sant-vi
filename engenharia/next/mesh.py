from collections import Counter
from pathlib import Path
from struct import unpack_from
import json
p=Path('C:/Sant-VI-dev/Next-build')
a=p/'corpus-base/dxil'; b=p/'corpus-next/dxil'
def psv(raw):
 u=lambda o:unpack_from('<I',raw,o)[0]
 for i in range(u(28)):
  k=u(32+4*i)
  if raw[k:k+4]==b'PSV0':
   return (u(k+48),u(k+52),u(k+56)),raw[k+24:k+28],raw[k+39]
 raise ValueError
pairs=Counter();folded=[];changed=0
for file in b.glob('*_Ms.dxil'):
 x=(a/file.name).read_bytes();y=file.read_bytes()
 if not y:continue
 t,o,d=psv(x);v,z,e=psv(y)
 assert (o,d)==(z,e),file
 pairs[t,v]+=1
 changed+=int(x!=y)
 if t!=v:
  assert t[0] in (64,96,128) and v==(32,1,1) and t[1:]==v[1:],file
  folded.append(file.name.split('__')[-2])
print(pairs,'folded',len(folded),'changed',changed)
Path('logs/mesh-ids.json').write_text(json.dumps(folded))
