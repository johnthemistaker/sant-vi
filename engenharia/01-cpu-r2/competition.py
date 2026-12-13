"""Attribute concurrent translation to submission order. No CPU run-state inference."""
from producer import *
def analyse(session):
 pre=sorted([(float(r['left']),float(r['right']),int(r['call']),r['class']) for r in csv.DictReader(open(f'evidence/{session}-pre.csv'))])
 ends=[x[1] for x in pre]
 assert ends==sorted(ends)
 ref=json.loads(Path(f'evidence/{session}-producer.json').read_text())
 n=ref['frames']
 lo=pre[0][0]-200000;hi=ends[-1]+200000
 buckets=[[] for _ in pre]; timelines=collections.defaultdict(list); first={};found=collections.Counter()
 def add(a,b,c):
  if b<=a:return
  i=bisect.bisect_right(ends,a)
  while i<len(pre) and pre[i][0]<b:
   x,y,call,_=pre[i]
   k=0 if c is None else 1 if c==call else 2 if c>call else 3
   buckets[i].extend([(max(x,a),k,1),(min(y,b),k,-1)])
   i+=1
 with open(prior/'temp'/session/'timeline.tsv','rb',buffering=4<<20) as f:
  next(f)
  for line in paced(f):
   if not line.startswith((b'thin_chunk\t',b'thin_back\t')):continue
   t=line.split(b'\t');a=int(t[4]);b=int(t[5])
   if b<lo or a>hi:continue
   back=t[7]
   if t[0]==b'thin_chunk':
    add(a,b,None)
    hist=timelines[back]
    if hist and hist[-1][2]:hist.clear()
    hist.append((a,b,int(t[10])))
   else:
    hist=timelines.pop(back,[])
    if hist and hist[-1][2] and hist[-1][1]<=a:
     c=int(t[2]);first[c]=min(first.get(c,hist[0][0]),hist[0][0])
     for u,v,_ in hist:add(u,v,c)
 spans=collections.defaultdict(list);out=[]
 for (x,y,c,label),events in zip(pre,buckets):
  p=x;active=[0]*4;counts=collections.Counter()
  def record(k,end):
   counts[k]+=end-p
   for g in ['all',label]:spans[g,k].append((p,end))
  for v,k,d in sorted(events+[(y,0,0)]):
   if p<v:
    total,own,future,earlier=active
    assert min(active)>=0 and total>=own+future+earlier
    record('pre',v)
    if own:record('same',v)
    else:
     record('noSame',v)
     if total==0:record('none',v)
     elif future:record('laterNoSame',v)
     elif earlier:record('earlierNoSame',v)
     else:record('unlinkedOnly',v)
     if total>=6:record('sixOther',v)
     if future>=6:record('sixLater',v)
     if future==1 and total==1:record('oneLaterOnly',v)
    if total>=6:record('six',v)
    if future:record('anyLater',v)
    p=v
   active[k]+=d
  assert not any(active)
  before=max(0,min(y,first[c])-x)
  for g in ('all',label):spans[g,'beforeFirst'].append((x,x+before))
  out.append(dict(call=c,group=label,start=x,end=y,first=first[c],beforeFirst=before,**counts))
 with open(f'evidence/{session}-competition.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=sorted(set().union(*(r.keys() for r in out))),restval=0);w.writeheader();w.writerows(out)
 result={}
 for group in ('all','named','zero'):
  times={k:round(sum(b-a for a,b in merge(v))/n/1000,6) for (g,k),v in spans.items() if g==group}
  assert times['same']==ref['groups'][group]['ms_frame']['sameTranslation']
  assert times['pre']==ref['groups'][group]['ms_frame']['pre']
  result[group]=times;print(session,group,times,flush=True)
 Path(f'evidence/{session}-competition.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':
 for session in ['s3-diag','s3-rua']:analyse(session)
