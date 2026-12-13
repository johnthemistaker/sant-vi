from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parent.parent/'01-cpu')
exec(Path('trace.py').read_text().split(' hist={}')[0]+ ' return frames')
for id in ('s3-rua','s3-diag'):
 fs=trace(id); ends=[b for a,b in fs]
 calls={r['call']:int(r['begin']) for r in csv.DictReader(open('evidence/'+id+'-calls.csv'))}
 d=collections.defaultdict(list);counts=collections.Counter()
 for r in csv.DictReader(open('evidence/'+id+'-gaps.csv')):
  a=int(r['end'])-float(r['gap_us']);b=int(r['start']);c=r['call']
  z='zero' if int(r['list'])==0 else 'named'
  counts[z]+=1
  for l,h in fs[bisect.bisect_right(ends,a):]:
   if l>=b:break
   for k in ('all',z):
    d[k].append((max(l,a),min(b,h)))
    if c in calls:
     d[k+' complete'].append((max(l,a),min(b,h)))
     d[k+' pre'].append((max(l,a),min(b,h,calls[c])))
 print(id,counts,{k:round(sum(y-x for x,y in merge(v))/len(fs)/1000,4) for k,v in d.items()})
for f in ('raw-0','alternate'):
 d=collections.defaultdict(list)
 for r in csv.DictReader(open('evidence/'+f+'.csv')):
  if r['stage']=='mixed' and r['workers']=='3' and r['ratio']=='32' and r['test'] in ('10','11','15') and (r['shape']=='1' or r['test']=='11'):
   d[r['session'],r['shape'],r['test']].append(float(r['a_us'])-float(r['b_us']))
 for k,v in sorted(d.items()):print(f,k,len(v),round(st.median(v),2),sum(i>0 for i in v))
for id in ('s3-rua','s3-diag'):
 pos=[0]*3
 for line in Path('evidence/'+id+'.txt').read_text().splitlines():
  if line.startswith('#'):continue
  _,lane,reads,writes,*rest=map(int,line.split())
  pos[0]+=writes;pos[1+lane]+=reads
 for stride in [1,64]:
  slots=[(lane*16384+(k*stride)%16384) for lane,n in enumerate(pos) for k in range(0,n,32 if lane else 8)]
  print(id,stride,'updates',len(slots),'unique',len(set(slots)))
