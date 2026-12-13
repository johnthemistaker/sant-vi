"""Union of actual wait spans, never a sum of thread times. Historical, with fixed timings."""
from training import *
from validation import parsecat
def merge(rs):
 out=[]
 for a,b in sorted(rs):
  if out and out[-1][1]>=a:out[-1]=(out[-1][0],max(b,out[-1][1]))
  else:out.append((a,b))
 return out
def overlap(rs,a,b):
 return sum(max(0,min(b,y)-max(a,x)) for x,y in rs if x<b and y>a)
def main():
 run=next((ab.parent/'sessoes').glob('20261212-005039*'))
 lines=re.sub(r'\x1b\[[0-9;]*m','',(run/'logs/play.err').read_text(encoding='utf8',errors='replace')).splitlines()
 start=next(ts(l) for l in lines if 'DLSS: feature made' in l)
 end=next(ts(l) for l in lines if 'title: suspending' in l)
 for k in ['texture_object','texture_retire','twin']:
  print(next(l for l in lines if f'kind="{k}"' in l))
 frames=[];wait=[];obj=[];evt=[]
 for l in lines:
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   last=int(m[1]);ds=json.loads(m[2]);first=last-sum(ds)
   if first>=start and last<=end:
    for d in ds:
     frames.append((first,first+d));first+=d
  if ' F2 ' not in l:continue
  if 'kind="wait"' in l:
   key=re.search(r'key=([a-f0-9]+)',l)[1];b=ts(l);a=b-int(re.search(r'wait_us=(\d+)',l)[1]);wait.append((a,b,key))
  if 'kind="texture_object"' in l:obj.append(dict(re.findall(r'(\w+)=([^\s]*)',l.replace('detail=',''))))
  if 'kind="pso"' in l and 'outcome=published' in l:
   v=dict(re.findall(r'(\w+)=([^\s]*)',l.replace('detail=','')))
   b=ts(l);a=b-int(v['elapsed_us']);evt.append((a,b,v['key']))
 assert len(frames)==5238
 dump('texture_objects.json',obj)
 rows=[]
 for name,keys in [('observed',set()),('f2-selected',parsecat(ab/'candidata/priority.f2')),('fit09',parsecat(root/'adaptive.f2')),('all',{k for a,b,k in wait})]:
  w=merge((a,b) for a,b,k in wait if k not in keys)
  union=merge((a,b) for a,b,k in wait)
  total=sum(b-a for a,b in frames)
  saved=overlap(union,frames[0][0],frames[-1][1])-overlap(w,frames[0][0],frames[-1][1])
  print(name,'removed_us',saved,'ceiling',len(frames)*1e6/(total-saved))
  rows.append(dict(name=name,union_removed_us=saved,fixed_time_ceiling=len(frames)*1e6/(total-saved)))
 excluded=[]
 for i,(a,b) in enumerate(frames):
  if b-a<=100000 or overlap(union,a,b):continue
  excluded.append(dict(frame=i+2518,duration=b-a,concurrent_publications=[k for x,y,k in evt if x<b and y>a]))
 print('no_wait',len(excluded),sum(n['duration'] for n in excluded),'overlapping pub',sum(bool(n['concurrent_publications']) for n in excluded))
 dump('wait-union.json',dict(rows=rows,no_wait=excluded))
if __name__=='__main__':main()
