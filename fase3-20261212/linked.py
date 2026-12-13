"""Approximate overlap of CPU work with the unsent GPU gaps on real movement intervals."""
from readgame import *
import collections,bisect,csv
root=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')
def merge(items):
 out=[]
 for a,b in sorted(items):
  if b<=a:continue
  if out and a<=out[-1][1]:out[-1]=(out[-1][0],max(out[-1][1],b))
  else:out.append((a,b))
 return out
def minus(xs,ys):
 out=[];j=0
 for a,b in xs:
  while j<len(ys) and ys[j][1]<=a:j+=1
  i=j
  while i<len(ys) and ys[i][0]<b:
   c,d=ys[i]
   if a<c:out.append((a,c))
   a=max(a,d);i+=1
  if a<b:out.append((a,b))
 return out
def dur(xs):return sum(b-a for a,b in xs)
def calc(n,first,last):
 d=root/n/'logs'
 lines=plain(d/'play.err')
 event=plain(d/'events.log')
 def photo(i):return round(next(ts(x) for x in event if x.endswith(f'capture {i:04}'))*1e6)
 lo,hi=map(photo,[first,last])
 clocks=[];frames=[];waits=[]
 for l in lines:
  if 'frame interval: asked' in l:clocks.append(round(ts(l)*1e6))
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   data=json.loads(m[2]);x=int(m[1])-sum(data)
   for v in data:
    if lo<=x and x+v<=hi:frames.append((x,x+v))
    x+=v
  if m:=re.search(r'S3 wait key=.*?wait_us=(\d+)',l):
   b=round(ts(l)*1e6);waits.append((b-int(m[1]),b))
 chunks={};linked={};busy=[];shape=collections.Counter();windows=collections.defaultdict(list);offsets=[];groups={};gaps=[];prev=None;work=[];lost=0;count=0
 interested=set(b'thin_back execute thin thin_wait origin close present title_signal title_wait thin_chunk rt_record submit submit_order submit_ask submit_uploads submit_dependencies submit_slots submit_card_before submit_send submit_plan submit_sweep send_groups heapfeed copy_send texture_send object_send mips_send small_send pieces_send feed_ready'.split())
 with (d/'timeline.tsv').open('rb',buffering=4<<20) as f:
  next(f)
  for row in f:
   count+=1
   k=row[:row.find(b'\t')]
   if k==b'interval':
    offsets.append(clocks[len(offsets)]-int(row.split(b'\t')[4]))
    offset=round(median(offsets))
   if not offsets:continue
   if not row.endswith(b'\t0\n'):lost=max(lost,int(row.rsplit(b'\t',1)[1]))
   if k==b'gpu_list':
    prev=row;continue
   if k==b'gap':
    v=row.split(b'\t')
    if v[8]!=b'0' or v[9]==b'0' or v[3] not in groups:continue
    u=prev.split(b'\t')
    if v[1:4]!=u[1:4] or u[7:9]!=v[7:9] or int(u[11])>int(u[9]):continue
    a,b=groups[v[3]]
    span=int(v[9])*1e6/int(v[12])
    gaps.append((a,b,span))
    busy.append((a,b,span,v[2]))
    continue
   if k not in interested:continue
   v=row.split(b'\t')
   a=int(v[4])+offset;b=int(v[5])+offset
   if b<lo or a>hi:continue
   if k==b'thin_chunk':
    shape[(int(v[8]),int(v[9]),int(v[10]))]+=1
    history=chunks.setdefault(v[7],[])
    if history and history[-1][2]:history.clear()
    history.append((a,b,v[10]==b'1'))
   if k==b'thin_back':
    history=chunks.pop(v[7],[])
    if history and history[-1][2] and history[-1][1]<=b:
     linked.setdefault(v[2],[]).extend((l,h) for l,h,_ in history)
    continue
   if k==b'origin':a=b-int(v[9])
   if k==b'send_groups':groups[v[3]]=(a,b)
   if k in (b'feed_ready',b'copy_send'):
    work.append([k.decode(),v[3].decode(),a-lo,int(v[8]),int(v[9]),b-a])
   else:windows[k.decode()].append((a,b))
   if k==b'copy_send':windows['copy_send'].append((a,b))
 assert len(clocks)==len(offsets)
 stable=[(a,b)for a,b in frames if b-a<=100000 and minus([(a,b)],merge(waits))==[(a,b)]]
 res=dict(session=n,cut=[first,last],frames=len(frames),steady_count=len(stable),rows=count,lost=lost,anchors=offsets,groups=len(groups),gaps=len(gaps))
 order='copy_send heapfeed pieces_send mips_send texture_send small_send object_send submit_ask submit_order submit_uploads submit_dependencies submit_slots submit_card_before submit_send submit_plan submit_sweep submit thin_wait thin execute present origin title_signal title_wait rt_record close thin_chunk'.split()
 for label,win in [('all',frames),('steady',stable)]:
  w=merge(win)
  obs={}
  for side,g in [('min',[(b-gap,a) for a,b,gap in gaps]),('max',[(a-gap,b) for a,b,gap in gaps])]:
   signal=merge(g);signal=minus(signal,minus(signal,w))
   rem=signal
   exclusive={}
   for k in order:
    reduced=minus(rem,merge(windows[k]))
    exclusive[k]=round((dur(rem)-dur(reduced))/len(win)/1000,4)
    rem=reduced
   assert abs(dur(signal)/len(win)/1000-sum(exclusive.values())-dur(rem)/len(win)/1000)<.005
   obs[side]=dict(ms=round(dur(signal)/len(win)/1000,4),exclusive=exclusive,other=round(dur(rem)/len(win)/1000,4))
  possible=merge([(a-t,b) for a,b,t,c in busy])
  for mode in ['min','max']:
   known=[]
   for x,y,length,call in busy:
    l,h=(y-length,x) if mode=='min' else (x-length,y)
    if h>l:known.extend((max(a,l),min(b,h))for a,b in linked.get(call,()) if a<h and b>l)
   hits=merge(known)
   obs[mode]['same_call_thin_ms']=round(dur(minus(hits,minus(hits,w)))/len(win)/1000,4)
   obs[mode]['same_call_after_execute_removed']=round(dur(minus(minus(hits,minus(hits,w)),merge(windows['execute'])))/len(win)/1000,4)
  res[label]=obs
 for label in ['copy_send','feed_ready']:
  ns=sorted(x[3]for x in work if x[0]==label)
  if ns:res[label]=dict(count=len(ns),med=median(ns),p95=ns[int(.95*len(ns))],p99=ns[int(.99*len(ns))],maximum=max(ns))
 with Path('evidence',n+'-shapes.csv').open('w',newline='') as f:
  writer=csv.writer(f);writer.writerow(['words','calls','close','count']);writer.writerows((*k,v)for k,v in sorted(shape.items()))
 print(n,len(stable),res['steady']['min']['same_call_thin_ms'],res['steady']['min']['same_call_after_execute_removed'],sum(shape.values()),flush=True)
 return res
if __name__=='__main__':
 for args in [('s3-confirm40',52,92),('s3-rua',88,132),('s3-diag',52,95)]:
  r=calc(*args)
  Path('evidence',args[0]+'-linked.json').write_text(json.dumps(r,indent=2))

