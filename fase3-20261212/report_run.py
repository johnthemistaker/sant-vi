from readgame import *
from collections import Counter
def extras(session):
 r=analyze(session)
 logs=session/'logs'
 events=plain(logs/'events.log')
 l=plain(logs/'play.err')
 mark=lambda msg:next((ts(x) for x in events if msg in x),None)
 a,b=mark('sample_start'),mark('sample_end')
 start=r['start'];dlss=mark('DLSS OK')
 spec={};create=[];wait=[];ready=None;status=[];details=[]
 for x in l:
  try:t=ts(x)
  except ValueError:continue
  if 'the title gets its input' in x:ready=t;status.append(x)
  if any(y in x for y in ['resident work issued','headroom reached','S3 create','S3 wait','uncached pipeline creation failed']):
   if 'S3 create' in x:
    row=dict(re.findall(r'(\w+)=([^\s]+)',x))
    create.append((t,row))
   elif 'S3 wait' in x:wait.append((t,x))
   else:status.append(x)
  if any(y in x for y in ['alias pool:', 'host device:','DLSS: feature made','Sant-VI RT positions','texture heaps','LARP_GPU_DETILE','LARP_HEAP_DIRECT','frame interval: asked','detiled on the GPU','per frame: moved','memory in use','safety floor','uploaded in place']):details.append(x)
 for part,lo,hi in [('startup',start,ready),('initial',dlss,a),('sample',a,b),('world',dlss,b)]:
  if not lo or not hi:continue
  rows=[v for t,v in create if lo<t<=hi]
  sub=r.setdefault(part,{})
  sub.update(nlogged=len(rows),slow100=sum(int(v['us'])>=100000 for v in rows),rejected=sum(int(v['rejected']) for v in rows),psowaits2=sum(lo<t<=hi for t,x in wait),worst_create=sorted(rows,key=lambda v:-int(v['us']))[:3])
  if 'memory' in sub:sub['samples']=len(sub['memory'])
 r.update(status=status,ready=ready-start if ready else None,details=details)
 dest=Path(__file__).parent/'evidence'/(session.name+'.json')
 dest.write_text(json.dumps(r,indent=2),encoding='utf8')
 print(session.name,r['complete'],r['ready'],r['world_s'],r['sample_s'],r['actions'],r['exit'].get('reason'),len(r['errors']))
 for k in ['sample','world']:
  if k in r:print(k,{x:round(v,3) if isinstance(v,float) else v for x,v in r[k].items() if x not in ('memory','blocks','zones','worst_create')})
 return r
if __name__=='__main__':
 for arg in sys.argv[1:]:extras(Path('C:/Sant-VI-dev/fase3-20261212/sessoes')/arg)
