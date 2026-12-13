from pathlib import Path
from statistics import median
import json,os,subprocess,sys,hashlib
from results import delta
root=Path(__file__).parent
exe=Path(sys.argv[1])
assert hashlib.sha256(exe.read_bytes()).hexdigest()==(root/'evidence/test.sha256').read_text().strip().lower()
out=root/'evidence'/sys.argv[2]
out.mkdir(exist_ok=False)
base={k:v for k,v in os.environ.items() if not k.startswith(('SANT_','LARP_'))}
raw=[]
for k in range(8):
 pair={'id':k,'order':'BA' if k%2 else 'AB'}
 for arm in pair['order']:
  env=base|dict(LARP_CARD_HEAPS='mixed128' if arm=='A' else 'ends128',SANT_INTERLEAVE='1')
  p=subprocess.run([exe,'--test-threads=1','--nocapture','--ignored','--exact','rt::gpu_test::composed::d3d_composed'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=100)
  (out/f"{k}-{arm}.txt").write_bytes(p.stdout)
  s=p.stdout.decode()
  assert p.returncode==0 and '1 passed; 0 failed' in s and 'rebar=true supported=true' in s and 'busy=true' in s
  allrows=[l.split() for l in s.splitlines() if l.startswith('COMBROW ')]
  assert len(allrows)==108 and len({r[-1] for r in allrows})==1
  rows=[r for r in allrows if r[2]==('0' if arm=='A' else '5')]
  assert len(rows)==18 and {int(r[1]) for r in rows}==set(range(1,19))
  pair[arm]={n:median(float(r[j])/u for r in rows) for n,j,u in [('allocate_us',3,1),('table_us',4,1),('locks',5,1),('page_KiB',6,1024),('record_us',7,1),('rt_us',8,1),('fence_us',9,1),('local_MiB',10,2**20),('shared_MiB',11,2**20)]}
  pair[arm]['hash']=rows[0][-1]
 assert pair['A']['hash']==pair['B']['hash']
 print(k,pair['order'],pair['A']['fence_us'],pair['B']['fence_us'],flush=True)
 raw.append(pair)
 (out/'pairs.json').write_text(json.dumps(raw,indent=2))
z={n:delta([r['A'][n] for r in raw],[r['B'][n] for r in raw]) for n in raw[0]['A'] if n!='hash'}
(out/'paired.json').write_text(json.dumps(z,indent=2))
for n,a in z.items():print(n,a['a']['median'],a['b']['median'],a['lower'])
# Contract only, no timing comparison. This fixture uses synthetic FXC inputs.
for a in ['0','1']:
 folder=exe.parent/sys.argv[2]/a
 folder.mkdir(parents=True)
 env=base|dict(TEMP=str(folder),TMP=str(folder),LARP_PSO_AHEAD=a,LARP_PSO_READ_AHEAD=a,LARP_LAZY_PIPELINES='1',LARP_WAIT_PIPELINES='1',
    LARP_PSO_SEED=str(folder/'seed.txt'),SANT_FIXTURE=str(folder),SANT_N='12',SANT_HITS='12',SANT_WASTE='0',SANT_RACE='6',SANT_SALT='93375511',SANT_LEAD='650',LARP_TABLE_PAGES='staged',LARP_RT_INDEXED='1',LARP_CARD_HEAPS='ends128')
 p=subprocess.run([exe,'--test-threads=1','--nocapture','--ignored','--exact','pipeline::replay::replay'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
 (out/f"psos-{a}.txt").write_bytes(p.stdout)
 assert p.returncode==0 and b'1 passed; 0 failed' in p.stdout
 h=p.stdout.decode().split(' hash=')[-1].split()[0]
 assert len(h)==64
 if a=='0':first=h
 else:assert first==h
print('PSO stress hash',h)

