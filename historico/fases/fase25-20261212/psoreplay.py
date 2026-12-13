"""Only generated HLSL and private fixtures, with two distinct test executable names."""
from pathlib import Path
import subprocess,sys,time,json,os,shutil,re,hashlib,statistics
root=Path(__file__).resolve().parent
ssd=Path('C:/Sant-VI-dev/fase25-20261212')
exe=Path(sys.argv[1])
tag=sys.argv[2]
assert re.fullmatch('[a-zA-Z0-9_-]+',tag)
d=ssd/tag;d.mkdir()
ev=root/'evidence'/tag;ev.mkdir()
env={k:v for k,v in os.environ.items() if not k.startswith(('LARP_','SANT_'))}
env.update(LARP_LAZY_PIPELINES='1',LARP_WAIT_PIPELINES='1',LARP_QUAD_VARIANT_WAIT='1',LARP_NVPROFILE_READONLY='1',LARP_PSO_AHEAD='1')
assert 'pid='+str(os.getppid()) in Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig').splitlines()
assert exe.parent==ssd and exe.name!='vodka.exe'
arms={}
for k in 'AB':
 arms[k]=d/('offline-psos-'+tag+'-'+k+'.exe')
 shutil.copyfile(ssd/'baseline25.exe' if k=='A' else exe,arms[k])
print('sha256',hashlib.sha256(exe.read_bytes()).hexdigest(),flush=True)
def run(label,k,opt,initial=None,trace=False):
 f=d/label/k;f.mkdir(parents=True)
 if initial:shutil.copytree(initial/'cache/blobs',f/'cache/blobs')
 e=env|dict(SANT_FIXTURE=str(f),TEMP=str(f),TMP=str(f),LARP_PSO_SEED=str(f/'seed.txt'),SANT_LATE='1')
 e.update(LARP_PSO_CATALOG=str(f/'index.f2'),LARP_PSO_DISK_CREATE='1',LARP_PSO_HOLD_MIB='48')
 if k=='B':
  e.update(LARP_PSO_ADAPTIVE='1',LARP_PSO_EPOCH='a'*64,LARP_PSO_OBSERVATIONS=str(f/'costs.s25'),SANT_LOADING='1')
 if trace:e.update(LARP_F2_TRACE='1',SANT_TRACE_TEST=str(ev/(label+k+'.trace')))
 e.update({a:str(b) for a,b in opt.items()})
 start=time.monotonic()
 res=subprocess.run([str(arms[k]),'--exact','--ignored','--nocapture','pipeline::replay::replay'],cwd=f,env=e,timeout=90,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
 log=res.stdout.decode('utf8','replace')
 (ev/(label+k+'.log')).write_text(log,encoding='utf8')
 assert res.returncode==0 and '1 passed' in log,log[-1400:]
 v={a:(b if a=='hash' else int(b)) for a,b in (x.split('=') for x in re.search('RESULT (.+)',log)[1].split())}
 v['wall_ms']=(time.monotonic()-start)*1000
 v['order']=json.loads(re.search(r'ORDER (\[.*?\])',log)[1])
 print(label,k,v['before'],v['wait_us'],v['submit_us'],v['made'],v['loaded'],flush=True)
 return v


from training import digest
def verify_costs(folder,n):
 header,body=(folder/'costs.s25').read_bytes().split(b'\n',1)
 assert header.decode().split()==['SANTCOST1','a'*64,digest(body)]
 rows=[r.split() for r in body.decode().splitlines()]
 assert len({r[0] for r in rows if r[2]!='18446744073709551615'})==n
 return rows
for i in range(int(sys.argv[3])):
 order='BA' if i%2 else 'AB'
 common=dict(SANT_N=24,SANT_WASTE=4,SANT_LEAD=770,SANT_ROUNDS=80,SANT_SALT=int(sys.argv[4])+i*5741)
 for mode in ['matched','selection','cached','no_lead']:
  cfg=common.copy()
  src=None
  if mode=='cached':
   src=d/('matched'+str(i))/'A';cfg.update(SANT_WASTE=0,SANT_LEAD=950)
  elif mode=='no_lead':cfg.update(SANT_LEAD=0,SANT_ROUNDS=44,SANT_SALT=common['SANT_SALT']+1234)
  elif mode=='selection':cfg.update(SANT_SALT=common['SANT_SALT']+3333)
  pair={}
  for k in order:
   # Cost-replay contrast with the old selection missing the expensive
   # burst (04..23); separate same-coverage case to isolate policy.
   hits=4 if mode in ('selection','cached') and k=='A' else 20
   pair[k]=run(mode+str(i),k,cfg|dict(SANT_HITS=hits),src)
  assert pair['A']['hash']==pair['B']['hash']
  rows=verify_costs(d/(mode+str(i))/'B',24)
  assert len(rows)>=24
  if mode=='cached':assert pair['A']['loaded']==pair['B']['loaded']==24
  with (ev/'pairs.jsonl').open('a') as log:print(json.dumps(dict(mode=mode,index=i,order=order,config=cfg,**pair)),file=log)
 if i==0:
  cfg=common|dict(SANT_HITS=20,SANT_WASTE=0,SANT_RACE=4,SANT_LEAD=900)
  reject=run('reject','B',cfg|dict(SANT_REJECT=1),d/'matched0/A',True)
  assert 'hr=0x80070057' in (ev/'rejectB.trace').read_text()
  failure=run('fault','B',cfg|dict(SANT_FAULT=1),None,True)
  assert 'probe_failed' in (ev/'faultB.trace').read_text()
  pressure=run('pressure','B',cfg|dict(SANT_PRESSURE=1,SANT_LEAD=35),None,True)
  assert pressure['before']==0 and len({reject['hash'],failure['hash'],pressure['hash']})==1
