"""CPU metadata only. Build a sparse index into the two append-only creation stores.
No shaders, driver objects or directory-enumeration caches are generated."""
from pathlib import Path
import json,struct,sys,hashlib
lab=Path(__file__).resolve().parent
audit=Path("S:/Sant-VI-dev/auditoria-upstreams-20261212-0022Z")
sys.path.insert(0,str(audit/'deps'))
from blake3 import blake3
base=Path("C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines")
def records(p,tag):
 data=p.read_bytes()
 assert data[:8]==tag
 i=8
 while i<len(data):
  n=struct.unpack_from('<I',data,i)[0]
  assert 0<n<=8<<20 and i+n+4<=len(data)
  yield i,data[i+4:i+4+n]
  i+=n+4
def digest(x):return blake3(x).hexdigest()
def build():
 recipes=base/'created-pipelines.bin'
 assert hashlib.sha256(recipes.read_bytes()).digest()==hashlib.sha256((lab/'catalog/created-pipelines.bin').read_bytes()).digest()
 keys=(lab/'catalog/catalog.tsv').read_text().splitlines()
 table={}
 for line,(at,record) in zip(keys,records(recipes,b'VICPSOS1'),strict=True):
  k,kind,shaders=line.split()
  hashes=[f'{struct.unpack_from("<Q",record,2+9*j)[0]:016x}' for j in range(record[0])]
  assert shaders.split(',')==hashes and k not in table
  table[k]=(kind,hashes,at,digest(record))
 loc={}
 for off,b in records(base/'created-shaders.bin',b'VICPSHD1'):
  k=digest(b)[:16]
  assert k not in loc
  loc[k]=off
 wanted={}
 for event in json.loads((audit/'slow-candidates.json').read_text()):
  if len(event['candidates'])!=1:continue
  c=event['candidates'][0]; k=c['key']; q=int(c.get('quad',False))
  if k not in table:continue
  kind,hashes,off,check=table[k]
  assert c['blob']==event['blob']
  if kind=='C':assert hashes==[c['shader']]
  else:assert c['first'] in hashes and (not c.get('pixel') or c['pixel'] in hashes)
  phase=0 if not event['main'] else (1 if event['frame']<3500 else (2 if event['frame']<8000 else 3))
  actual=digest((k+' quad mask').encode())[:32] if q else k
  wanted[actual]=dict(key=k,quad=q,kind=kind,phase=phase,ms=event['ms'],frame=event['frame'],run=event['session'],record=off,check=check,containers=[loc[h] for h in hashes],blob=c['blob'])
 rows=sorted(wanted.values(),key=lambda r:(r['phase'], -r['ms'], r['key']))
 assert len([r for r in rows if r['kind']=='C' and r['run']==3])==11
 raw=''.join(f"{r['phase']} {r['ms']} {r['key']} {r['quad']} {r['record']} {r['check']} "+' '.join(map(str,r['containers']))+'\n' for r in rows).encode()
 (lab/'catalog/priority.f2').write_bytes(('SANTCAT1 '+digest(raw)+'\n').encode()+raw)
 (lab/'evidence/selection.json').write_text(json.dumps(rows,indent=1))
 print('recipes',len(table),'shaders',len(loc),'selected',len(rows),'quads',sum(x['quad'] for x in rows),'R3',sum(x['run']==3 for x in rows))
if __name__=='__main__':build()
