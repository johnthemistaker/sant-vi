"""Compare paired local databases read-only. No driver API. Fail on any unexplained byte."""
from pathlib import Path
import struct,hashlib,json
from collections import Counter
def h(x):return hashlib.sha256(x).hexdigest()
def compare(x,y):
 assert len(x)==len(y)==1946052
 nums=lambda b,a,end:struct.unpack_from('<%dI'%((end-a)//4),b,a)
 assert x[:60]==y[:60] and x[64:147456]==y[64:147456] and x[1027592:]==y[1027592:]
 assert x[1022184:1022216]==y[1022184:1022216]
 def groups(b,start,end,indexes):
  parts=[];pos=start;offsets=set(indexes);seen=set()
  while pos<end:
   tag,length=struct.unpack_from('<HH',b,pos)
   assert tag==0x16e and length>=16 and not length%4,(pos,tag,length)
   if pos in offsets:parts.append([]);seen.add(pos)
   parts[-1].append(b[pos:pos+length])
   pos+=length
  assert seen==offsets and pos==end and len(seen)==len(indexes)
  return parts
 def parse(b):
  p=nums(b,147456,151964)
  t=nums(b,1022216,1022752)
  return groups(b,151964,1022184,p),groups(b,1022752,1027592,t[1::3]),t[::3],t[2::3]
 a,b,c,d=parse(x);aa,bb,cc,dd=parse(y)
 assert c==cc and d==dd
 v=[]
 for orig,new in [(a,aa),(b,bb)]:
  assert len(orig)==len(new)
  assert all(Counter(i)==Counter(j) for i,j in zip(orig,new))
  v.append(dict(groups=len(orig),records=sum(map(len,orig)),permuted=sum(i!=j for i,j in zip(orig,new)),canonical=h(b''.join(b''.join(sorted(i)) for i in orig))))
 return dict(sha256=[h(x),h(y)],bytes=len(x),different_bytes=sum(i!=j for i,j in zip(x,y)),word60=[nums(z,60,64)[0] for z in (x,y)],record_sets=v)
if __name__=='__main__':
 folder=Path('C:/ProgramData/NVIDIA Corporation/Drs')
 paths=[folder/f'nvdrsdb{i}.bin' for i in range(2)]
 print(compare(*(p.read_bytes() for p in paths)))
