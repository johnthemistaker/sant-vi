"""Differential CPU model. No COM objects, simulated reuse, costs in logical operations."""
import random,collections,json,itertools
from pathlib import Path
H=1<<62
def reference(events,waiting,live):
 visible={x:0 for x in live};notify=[];retired=[]
 for x,o in events:
  if o not in waiting.get(x,[]):continue
  while waiting[x][0]!=o:retired.append(waiting[x].pop(0))
  waiting[x].pop(0)
  if x not in visible:retired.append(o);continue
  retired.append(visible[x]);visible[x]=o;notify.append(x)
 return visible,waiting,retired,notify
def batch(events,waiting,live):
 shown=dict.fromkeys(live,0);retired=[];changes={}
 for key,who in events:
  q=waiting.get(key,[])
  for i,v in enumerate(q):
   if v is who:
    retired.extend(q[:i]);del q[:i+1]
    if key in shown:
     retired.append(shown[key]);shown[key]=v;changes[key]=None
    else:retired.append(v)
    break
 return shown,waiting,retired,list(changes)
def main():
 rng=random.Random(7901)
 results={}
 for size in (0,1,4,32,256):
  n=collections.Counter()
  for t in range(100):
   keys=[H+x for x in (17,18,19,17+16384,17+(1<<32))]
   live=keys[:-1]
   slots={x:[rng.randrange(12) for j in range(3)] for x in keys}
   waiting={x:[object() for _ in range(rng.randrange(10))] for x in keys}
   seq=[(k,rng.choice(waiting[k]+[object()])) for k in rng.choices(keys,k=size)]
   a=reference(seq,{k:q[:] for k,q in waiting.items()},live)
   b=batch(seq,{k:q[:] for k,q in waiting.items()},live)
   assert a[:3]==b[:3] and list(dict.fromkeys(a[3]))==b[3]
   # The actual base already remakes the union once, including unchanged submissions.
   wanted=[]
   for k,_ in seq:
    for i in slots[k]:
     if i not in wanted:wanted.append(i)
   assert wanted==list(dict.fromkeys(i for k in dict(seq) for i in slots[k]))
   n.update(submitted=len(seq),single_locks=len(seq),batch_locks=int(bool(seq)),single_told=len(a[3]),batch_told=len(b[3]),slots=len(wanted),no_change=int(not a[3]))
  results[size]=n
 # Legal serializations under an index lock: registration/check is indivisible.
 # A reader created before exchange must be invalidated or see a changed stamp.
 for collision in (False,True):
  for order in itertools.permutations('srpec'):
   if not(order.index('s')<order.index('r')<order.index('p') and order.index('e')<order.index('c')):continue
   stamp=0;visible=1;published=None
   for op in order:
    if op=='s':snapshot=stamp
    elif op=='r':read=visible
    elif op=='p' and stamp==snapshot:published=read
    elif op=='e':
     stamp+=1
     if not collision:visible=2
    elif op=='c' and not collision:published=None
   assert published in [None,visible]
 # Negative controls. A stale instance must not advance the replacement and a slot cannot
 # be reused before its retiring fence, even for an update of a subrange.
 old,new=object(),object()
 assert batch([(H,old)],{H:[new]},[H])[0][H]==0
 assert batch([(H,new)],{H:[new]},[H])[0][H] is new
 assert batch([(H,old)],{H:[old]},[])[0]=={}
 # Independent per-byte oracle for partial aliases and event ordering.
 for _ in range(1000):
  end=rng.randrange(64)
  writes=[(a,min(64,a+rng.randrange(1,16)),rng.randrange(256)) for a in rng.choices(range(64),k=9)]
  buf=bytearray(64)
  for a,b,v in writes:buf[a:b]=bytes([v])*(b-a)
  assert list(buf[:end])==[next((v for a,b,v in reversed(writes) if a<=i<b),0) for i in range(end)]
 # A reduced-width stamp produces ABA after a full cycle. Index by exact live identity.
 stale=object();current=stale;stamp=255;observed=stamp
 for _ in range(256):current=object();stamp=(stamp+1)&255
 assert observed==stamp and stale is not current
 # Single-slot model. Pending readers extend old allocation until the max completed
 # fence on BOTH queues. Check against an exhaustive outstanding-reference oracle.
 for _ in range(1000):
  readers=[(rng.randrange(2),rng.randrange(1,32)) for n in range(rng.randrange(1,32))]
  until=[max((f for q,f in readers if q==i),default=0) for i in range(2)]
  done=[rng.randrange(32),rng.randrange(32)]
  safe=all(x<=y for x,y in zip(until,done))
  assert safe==all(done[q]>=f for q,f in readers)
 # Two notifications vs one initial/final transition are distinguishable mid-drain.
 a,b=object(),object()
 assert reference([(H,a)],{H:[a,b]},[H])[0][H] is a
 assert batch([(H,a),(H,b)],{H:[a,b]},[H])[0][H] is b
 # Monotonic history lookup, inclusive end and full-scan fallback for overwritten entries.
 def lookup(first,size,after,upto):
  if upto<=after:return []
  if after+1<first or upto>=first+size:return None
  return list(range(after+1-first,upto-first+1))
 for first in (1,71,2**64-100):
  for n in (0,1,17,65):
   for c in range(500):
    after=first+rng.randrange(-1 if first==1 else -4,75)
    upto=first+rng.randrange(0,80)
    ids=list(range(first,first+n))
    selected=[j for j,item in enumerate(ids) if after<item<=upto]
    expected=selected if len(selected)==max(0,upto-after) else None
    assert lookup(first,n,after,upto)==expected
 assert lookup(1,4096,0,48000) is None and len(lookup(1,65536,0,48000))==48000
 Path('evidence/mips-model.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':main()
