from readgame import *
from collections import Counter
root=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')
def capture(n):
 s=root/n;r=analyze(s)
 log=plain(s/'logs/play.err')
 ev=plain(s/'logs/events.log')
 cfg=json.loads((s/'logs/config.json').read_text(encoding='utf8'))
 d=r['exit']
 assert d['before']==d['after'] or n=='s3-cold32'
 assert r['complete'] and (r['actions']==[f'{i} ok=True'for i in range(4)] or any('street_observer' in y for y in ev))
 assert all('game window handle is no longer valid' in msg for j,msg in r['errors']),r['errors']
 assert all(cfg['env'][k]==v for k,v in {'LARP_FRAME_GENERATION':'off','LARP_RR':'off','LARP_DLSS_PRESET':'K','LARP_UPSCALER':'dlss','LARP_RT_INDEXED':'1','LARP_TABLE_PAGES':'staged','LARP_WAIT_PIPELINES':'1','LARP_QUAD_VARIANT_WAIT':'1'}.items())
 assert any('DLSS: feature made' in x and 'render=1280x720 output=1920x1080' in x and 'preset="K"' in x and 'ray_reconstruction=false' in x for x in log)
 sample=next(ts(x)for x in ev if 'sample_start' in x)
 stop=next(ts(x)for x in ev if 'sample_end' in x)
 intervals=[];late=[];mem=[];alias=None;block=None;prep=0;rejected=0;updates=[];maxcreate=[0,0]
 for x in log:
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',x):
   vals=json.loads(m[2]);t=int(m[1])-sum(vals)
   for v in vals:
    if t>=sample*1e6 and (t+v)<=(sample+5.5)*1e6:intervals.append(v)
    if t>=(sample+5.5)*1e6 and (t+v)<=stop*1e6:late.append(v)
    t+=v
  if m:=re.search(r'(\d+) MB in \d+ heap\(s\) of (tiles|placed)',x):alias=int(m[1])
  if m:=re.search(r'top block (\d+) MiB',x):block=int(m[1])
  if 'S3 create' in x:
   m=re.search(r'cached_us=(\d+) cold_us=(\d+) rejected=(\d+)',x)
   if m:
    rejected+=int(m[3])
    if ts(x)<sample:
     maxcreate=[max(a,int(b)/1000) for a,b in zip(maxcreate,m.groups()[:2])]
  if 'title gets its input' in x:prep=ts(x)-r['start']
  if 'the layer' in x and 'own memory in use' in x and sample<=ts(x)<=stop:
   take=lambda pat:int(m[1]) if (m:=re.search(pat,x)) else 0
   mem.append(dict(alias=take('alias pool, shared (\\d+)'),geometry=take('geometry pieces (\\d+)'),texobjects=take('texture objects (\\d+)'),tex=take('streamed textures (\\d+)'),rt=take('ray tracing (\\d+)'),title=take('title memory copies (\\d+)'),free=take("free in the layer's heaps there (\\d+)"),unusedtex=take("in the streamed textures' heaps (\\d+)")))
  if 'S3 wait' in x and sample<=ts(x)<=stop:updates.append(x)
 if n.startswith('s3'):
  assert any('indexed FP32 positions enabled' in x for x in log)
  assert any('list-local descriptor pages staged=true' in x for x in log)
  assert block==int(cfg['env']['LARP_TEX_BLOCK_MB'])
  assert any('heap(s) of tiles' in x for x in log)==(cfg['env']['LARP_ALIAS_TILED']=='1')
 p=r['sample']
 return dict(name=n,sha256=cfg['sha256'],fps_target=cfg['env']['LARP_FRAME_RATE'],clock=dict(Counter(re.search(r'clock_us=(\d+)',x)[1]for x in r['clock'])),block=block,alias=alias,memory={k:median(x[k]for x in mem)for k in mem[0]} if mem else {},maxcreate=maxcreate,refused=rejected,menu=prep,dlss=r['world_s'],start=r['sample_s'],sample={k:v for k,v in p.items() if k not in ('memory','blocks','zones')},num=len(p['memory']),overmax=max(u-b for u,b,v in p['memory']),world={k:v for k,v in r['world'].items() if k not in ('memory','blocks','zones')},opening=metrics(intervals),after=metrics(late),asks=updates)
if __name__=='__main__':
 records=[]
 for n in ('sant-control-02','sant-control-warm','s3-cold32','s3-plain','s3-tiled','s3-64','s3-128','s3-direct','s3-detile','s3-compact','s3-40','s3-diag','s3-final','s3-rua'):
  if not (root/n/'logs/exit.json').exists():continue
  row=capture(n);records.append(row);r=row['sample']
  print(n,' '.join(str(round(r[k],2)) for k in ['fps','p50','p95','p99','worst','gt100','gt500','gt1000','pso50_s','draws','local_median','over']),row['overmax'],round(row['opening'].get('fps',0),2),row['memory'].get('alias'),row['refused'])
 Path('evidence/matrix.json').write_text(json.dumps(records,indent=2),encoding='utf8')
