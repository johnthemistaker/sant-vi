from pathlib import Path
import csv,collections
d=Path(__file__).resolve().parent
def read(f):
 with f.open() as h:return list(csv.DictReader(h))
for s in ('s3-rua','s3-diag'):
 calls={int(r['call']):int(r['lists']) for r in read(d.parent/'01-cpu/evidence'/(s+'-calls.csv'))}
 pre=collections.Counter()
 for r in read(d.parent/'01-cpu-r2/evidence'/(s+'-pre.csv')):
  c=int(r['call']);assert calls[c]==int(r['lists'])
  pre[c]+=float(r['right'])-float(r['left'])
 print(s,len(calls),len(pre))
 for n in ['32','outros','31','33','1-8','9-31','>32']:
  group=[c for c,v in calls.items() if {'32':v==32,'outros':v!=32,'31':v==31,'33':v==33,'1-8':1<=v<=8,'9-31':9<=v<=31,'>32':v>32}[n]]
  if not group:continue
  t=sum(pre[c] for c in group);k=sum(pre[c]>0 for c in group)
  print(n,len(group),k,round(100*len(group)/len(calls),2),round(100*k/len(group),2),round(100*t/sum(pre.values()),2),round(t/len(group),1))
 frames=collections.defaultdict(list)
 for r in read(d.parent/'01-cpu/evidence'/(s+'-calls.csv')):frames[int(r['frame'])].append((int(r['begin']),int(r['call'])))
 for pos in ['first','middle','last']:
  for size in (32,33):
   g=[c for rows in frames.values() for j,(_,c) in enumerate(sorted(rows)) if calls[c]==size and ('first' if j==0 else 'last' if j==len(rows)-1 else 'middle')==pos]
   if g:print(pos,size,len(g),round(100*sum(pre[c]>0 for c in g)/len(g),2),round(100*sum(pre[c] for c in g)/sum(pre.values()),2))
