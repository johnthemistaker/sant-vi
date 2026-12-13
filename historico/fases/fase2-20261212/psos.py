"""Only generated HLSL and private fixtures, with two distinct test executable names."""
from pathlib import Path
import subprocess,sys,time,json,os,shutil,re,hashlib,statistics
root=Path(__file__).resolve().parent
ssd=Path('C:/Sant-VI-dev/fase2-20261212')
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
 shutil.copyfile(exe,arms[k])
print('sha256',hashlib.sha256(exe.read_bytes()).hexdigest(),flush=True)
def run(label,k,opt,initial=None,trace=False):
 f=d/label/k;f.mkdir(parents=True)
 if initial:shutil.copytree(initial/'cache/blobs',f/'cache/blobs')
 e=env|dict(SANT_FIXTURE=str(f),TEMP=str(f),TMP=str(f),LARP_PSO_SEED=str(f/'seed.txt'),SANT_LATE='1')
 if k=='B':e.update(LARP_PSO_CATALOG=str(f/'index.f2'),LARP_PSO_DISK_CREATE='1',LARP_PSO_HOLD_MIB='48')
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
for i in range(int(sys.argv[3])):
 cfg=dict(SANT_N=24,SANT_HITS=18,SANT_WASTE=2,SANT_LEAD=500,SANT_ROUNDS=80,SANT_SALT=int(sys.argv[4])+i*1969)
 order='AB' if i%2==0 else 'BA'
 for mode in ['late','cached','writeonly']:
  conf=cfg.copy()
  if mode=='writeonly':conf.update(LARP_PSO_HOLD_MIB=0)
  initial=d/('late'+str(i))/'A' if mode=='cached' else None
  if mode=='cached':conf.update(SANT_LEAD=850,SANT_WASTE=0)
  pair={k:run(mode+str(i),k,conf,initial) for k in order}
  a=pair['A'];b=pair['B']
  assert a['hash']==b['hash'] and a['before']==0
  if mode=='late':assert b['before']>0
  if mode=='writeonly':assert b['loaded']>0
  if mode=='cached':assert b['loaded']==a['loaded']==24
  with (ev/'pairs.jsonl').open('a') as log:print(json.dumps(dict(mode=mode,index=i,order=order,config=conf,**pair)),file=log)
 if i==0:
  reject=run('reject','B',cfg|dict(SANT_REJECT=1,SANT_RACE=4,SANT_LEAD=850),d/'late0/A',True)
  log=(ev/'rejectB.trace').read_text()
  assert 'hr=0x80070057' in log and reject['hash']==a['hash']
  r=run('failure','B',cfg|dict(SANT_FAULT=1,SANT_RACE=6,SANT_LEAD=600),None,True)
  assert 'probe_failed' in (ev/'failureB.trace').read_text() and r['hash']==a['hash']
  r=run('pressure','B',cfg|dict(SANT_PRESSURE=1,SANT_LEAD=30),None,True)
  assert r['before']==0 and r['hash']==a['hash']
