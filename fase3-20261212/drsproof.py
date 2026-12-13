from pathlib import Path
import json,hashlib,struct
from collections import Counter
from datetime import datetime,timezone
def h(b):return hashlib.sha256(b).hexdigest()
def records(b,table,extra,first,stop):
 index=table;tail=extra;pos=first;sets=[]
 while index<extra:
  code,n,ref=struct.unpack_from('<III',b,index);index+=12
  if n==1:items=[ref]
  else:
   assert ref==tail and n>1
   items=struct.unpack_from('<%dI'%n,b,tail);tail+=n*4
  row=[]
  for off in items:
   assert off==pos,(pos,off)
   tag,length=struct.unpack_from('<HH',b,pos)
   assert tag==0x16e and length>=16 and not length%4,(pos,tag,length)
   row.append(b[pos:pos+length]);pos+=length
  sets.append((code,row))
 assert pos==stop and tail==first and index==extra,(pos,tail,index)
 return sets
def compare(x,y):
 assert len(x)==len(y)==1946052
 assert x[:60]==y[:60] and x[64:120]==y[64:120] and x[1022184:1022212]==y[1022184:1022212] and x[1027592:]==y[1027592:]
 v=[]
 for seg in [(120,147456,151964,1022184),(1022212,1022620,1022752,1027592)]:
  a,b=[records(blob,*seg) for blob in (x,y)]
  assert len(a)==len(b)
  assert all(c==d and Counter(i)==Counter(j) for (c,i),(d,j) in zip(a,b))
  v.append(dict(groups=len(a),records=sum(len(r) for k,r in a),permuted=sum(i!=j for i,j in zip(a,b)),canonical=h(b''.join(struct.pack('<II',k,len(r))+b''.join(sorted(r)) for k,r in a))))
 return dict(sha256=[h(x),h(y)],bytes=len(x),different_bytes=sum(i!=j for i,j in zip(x,y)),word60=[struct.unpack_from('<I',z,60)[0] for z in (x,y)],record_sets=v)
if __name__=='__main__':
 folder=Path('C:/ProgramData/NVIDIA Corporation/Drs')
 paths=[folder/f'nvdrsdb{i}.bin' for i in range(2)]
 result=compare(*(p.read_bytes() for p in paths))
 result['mtimes']=[datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat() for p in paths]
 result['selector']=(folder/'nvdrssel.bin').read_bytes().hex()
 print(json.dumps(result,indent=2))
