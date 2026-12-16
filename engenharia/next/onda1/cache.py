from pathlib import Path
import json,hashlib,os,sys
from collections import Counter
p=Path('C:/Sant-VI-dev/Sant-VI-Next')
c=p/'partida/cache'; root=c/'pipelines/blobs'
def inventory():
 m=(root/'warm-manifest-v1.bin').read_bytes()
 assert m[:8]==b'VICMAN01' and (len(m)-40)%32==0
 records=[m[i+16:i+32].hex() for i in range(40,len(m),32)]
 def entries(dir):
  return {f.name+k.name:k.stat().st_size for f in dir.iterdir() if f.is_dir() for k in f.iterdir() if k.is_file()}
 blobs=entries(root); shaders=entries(c/'shaders')
 def record(items):
  return dict(files=len(items),bytes=sum(items.values()),index=hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest())
 assert set(records).issubset(blobs) and all(blobs[x]>32 for x in records)
 return dict(id=m[8:40].hex(),records=len(records),blobs=record(blobs),shaders=record(shaders),metadata={k.name:hashlib.sha256(k.read_bytes()).hexdigest() for k in [root/'warm-manifest-v1.bin',*(c/'pipelines').glob('*.bin'),*c.glob('preparado-*')]})
r=inventory();f=Path(__file__).with_name('cache-before.json')
if not f.exists():f.write_text(json.dumps(r,indent=2))
assert json.loads(f.read_text())==r
print(r)

