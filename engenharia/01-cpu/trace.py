"""Read archived event data only. All times below are host microseconds unless marked."""
import re,csv,json,statistics as st,bisect,collections,math,sys
from pathlib import Path
from datetime import datetime
D=Path('../../fase3-20261212/evidence')
def lines(p):return re.sub(r'\x1b\[[0-9;]*m','',p.read_text('utf8',errors='replace')).splitlines()
def ts(l):return round(datetime.fromisoformat(l.split()[0]).timestamp()*1e6)
def stats(x):
 x=sorted(x)
 if not x:return {}
 return dict(n=len(x),mean=st.mean(x),median=st.median(x),p95=x[math.ceil(.95*len(x))-1],p99=x[math.ceil(.99*len(x))-1],max=x[-1])
def merge(r):
 out=[]
 for a,b in sorted(r):
  if a>=b:continue
  if out and a<=out[-1][1]:out[-1]=(out[-1][0],max(b,out[-1][1]))
  else:out.append((a,b))
 return out
def trace(id):
 path=Path('temp',id)
 base=json.loads((D/(id+'-linked.json')).read_text())
 marks=lines(path/'events.log')
 offset=round(st.median(base['anchors']))
 lo,hi=[next(ts(l) for l in marks if l.endswith(f'capture {i:04}'))-offset for i in base['cut']]
 frames=[];wait=[]
 for l in lines(path/'play.err'):
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   data=json.loads(m[2]);a=int(m[1])-offset-sum(data)
   for dt in data:
    if lo<=a and a+dt<=hi and dt<=100000:frames.append((a,a+dt))
    a+=dt
  if m:=re.search(r'S3 wait key=.*?wait_us=(\d+)',l):
   b=ts(l)-offset;wait.append((b-int(m[1]),b))
 frames=[(a,b) for a,b in frames if not any(c<b and d>a for c,d in wait)]
 assert len(frames)==base['steady_count']
 ends=[b for a,b in frames]
 def frame(t):
  i=bisect.bisect_right(ends,t)
  return i if i<len(ends) and frames[i][0]<=t else -1
 hist={}; batches=collections.defaultdict(list); spans={}; groups={}; gaps=[]; holds=collections.Counter(); links=miss=0
 selected=set(b'thin_chunk thin_back thin thin_wait thin_pending send_groups submit_slots submit_ask submit_uploads mips_send submit_order copy_send heapfeed'.split())
 prev=None; phases=collections.defaultdict(list)
 with (path/'timeline.tsv').open('rb',buffering=4194304) as f:
  next(f)
  for n,row in enumerate(f,1):
   k=row[:row.find(b'\t')]
   if k==b'gpu_list':prev=row;continue
   if k==b'gap':
    t=row.split(b'\t')
    if t[8]!=b'0' or t[9]==b'0' or t[3] not in groups:continue
    u=prev.split(b'\t')
    if u[1:4]!=t[1:4] or u[7:9]!=t[7:9] or int(u[11])>int(u[9]):continue
    a,b,c=groups[t[3]]
    if c!=t[2]:continue
    gaps.append((a,b,int(t[9])*1e6/int(t[12]),c,t[3],t[7],int(t[10])*1e6/int(t[12]),int(t[11])))
    continue
   if k in (b'execute',b'present',b'rt_record',b'thin_chunk',b'thin_wait',b'close',b'submit',b'title_wait',b'title_signal'):
    r=row.split(b'\t',7);start=int(r[4]);end=int(r[5])
    if lo<=end and start<=hi:phases[k.decode()].append((start,end))
   if k not in selected:continue
   t=row.split(b'\t');a=int(t[4]);b=int(t[5])
   if b<lo-200000 or a>hi+200000:continue
   c=t[2];s=t[3]
   if k==b'thin_chunk':
    h=hist.setdefault(t[7],[])
    if h and h[-1][4]:h.clear()
    h.append((a,b,int(t[6]),int(t[9]),int(t[10])))
   elif k==b'thin_back':
    h=hist.pop(t[7],[])
    if h and h[-1][4] and h[-1][1]<=a:
     batches[c].append((int(t[8]),h));links+=1
    else:miss+=1
   elif k==b'send_groups':groups[s]=(a,b,c)
   else:spans.setdefault((k,c if k.startswith(b'thin') else s),[]).append((a,b,int(t[7])))
 rows=n
 assert rows==base['rows']
 def ov(r,x,y):return sum(b-a for a,b in merge((max(a,x),min(b,y)) for a,b,*_ in r))
 def parts(x,y):
  i=bisect.bisect_right(ends,x)
  while i<len(ends) and frames[i][0]<y:
   a,b=frames[i];yield max(a,x),min(b,y);i+=1
 def shape(c):
  r=batches.get(c,[])
  return [e for _,h in r for e in h]
 allg=collections.defaultdict(list);cases=[];tails=[];bins=collections.Counter()
 with open('evidence/'+id+'-gaps.csv','w',newline='') as out:
  w=csv.writer(out);w.writerow('call submission list start end gap_us queued_us behind thin_us lists pending last_index last_close_us'.split())
  for a,b,dt,c,s,l,q,behind in gaps:
   thin=spans.get((b'thin',c),[])
   if not list(parts(a-dt,b)):continue
   chunks=shape(c)
   pending=spans.get((b'thin_pending',c),[])
   last=max(((h[-1][1],idx,h) for idx,h in batches.get(c,[])),default=(0,-1,[]))
   w.writerow([int(c),int(s),int(l),a,b,dt,q,behind,ov(thin,a-dt,b),len(batches.get(c,[])),pending[0][2] if pending else 0,last[1],last[0]])
   for tag,start,end in [('min',b-dt,a),('max',a-dt,b)]:
    for x,y in parts(start,end):
     def put(k,r):
      allg[tag,k].extend((max(i,x),min(j,y)) for i,j,*_ in r if i<y and j>x)
     put('gap',[(x,y)]);put('sameBatch',chunks);put('lastList',last[2]);put('thin',thin)
     if thin:
      put('beforeExecute',[(x,thin[0][0])])
      put('readyToExit',[(max(thin[0][0],last[0]),thin[0][1])] if last[0] and len(batches[c])==thin[0][2] else [])
      put('lastDuringDrain',[(max(i,thin[0][0]),min(j,thin[0][1])) for i,j,*_ in last[2]])
     for k in selected-{b'thin_chunk',b'thin_back',b'thin',b'send_groups'}:
      put(k.decode(),spans.get((k,c if k.startswith(b'thin') else s),[]))
 for (k,c),r in spans.items():
  if k!=b'thin':continue
  a,b,n=r[0];fi=frame(a)
  if fi<0 or b>ends[fi]:continue
  batch=batches.get(c,[])
  if len(batch)!=n:continue
  chunks=shape(c);p=spans.get((b'thin_pending',c),[])
  last=max((e[1] for e in chunks),default=0)
  if p:tails.append(b-max(a,last))
  cases.append([fi,int(c),a,b,n,len(chunks),sum(x[3] for x in chunks),len({x[2] for x in chunks}),p[0][2] if p else 0,ov(chunks,a,b),ov(spans.get((b'thin_wait',c),[]),a,b)])
  bins[fi]+=sum(x[3] for x in chunks)
 with open('evidence/'+id+'-calls.csv','w',newline='') as out:
  w=csv.writer(out);w.writerow('frame call begin end lists chunks calls tids pending working waiting'.split());w.writerows(sorted(cases))
 # Four quantiles across complete batches. Keep order per list and CPU time windows.
 ids=sorted(bins,key=bins.get)
 pick=[ids[int(len(ids)*p)] for p in [.1,.45,.75,.95]]
 with open('evidence/'+id+'-sample.csv','w',newline='') as out:
  w=csv.writer(out);w.writerow('frame call list chunk start end tid calls close'.split())
  for fi,c,*_ in sorted(cases):
   if fi not in pick:continue
   for idx,h in batches[str(c).encode()]:
    for j,(x,y,t,m,z) in enumerate(h):w.writerow([fi,c,idx,j,x,y,t,m,z])
 def meeting(x,y):
  i=j=0;total=0
  while i<len(x) and j<len(y):
   total+=max(0,min(x[i][1],y[j][1])-max(x[i][0],y[j][0]))
   if x[i][1]<y[j][1]:i+=1
   else:j+=1
  return round(total/len(frames)/1000,5)
 pre=merge(allg['min','beforeExecute'])
 prior={k:meeting(pre,merge(v)) for k,v in phases.items()}
 report=dict(before_overlaps_ms=prior,id=id,frames=len(frames),rows=rows,anchors=base['anchors'],links=links,miss=miss,complete=len(cases),pending=len(tails),ready_to_exit_us=stats(tails),wait_us=stats([x[-1] for x in cases if x[-1]]),tids=stats(x[7] for x in cases),sample=pick,ms_per_frame={tag:{k:round(sum(b-a for a,b in merge(r))/1000/len(frames),5) for (side,k),r in allg.items() if side==tag} for tag in ('min','max')})
 print(report,flush=True)
 Path('evidence/'+id+'-join.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
 for id in sys.argv[1:] or ['s3-diag','s3-rua']:trace(id)
