"""Read-only verification for the offline laboratory. Never starts a runtime."""
from pathlib import Path
import hashlib, json, subprocess, struct, re
from results import collect,delta
from source_audit import check
from statistics import median
root=Path(__file__).resolve().parent
ev=root/'evidence'
ssd=Path('C:/Sant-VI-dev/runtime-20261211')
stage=ssd/'candidata'
ref=Path('C:/Sant-VI-dev/pso-20261211/candidata')
dxc='C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe'
def git(*args):
 return subprocess.check_output(['git','-C',root/'src',*args]).decode('utf8').strip()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest().upper()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def get_abi(path):
 dump=subprocess.check_output([dxc,'-dumpbin',path]).decode('utf8')
 rows=dump.split('; Resource Bindings:',1)[1].split('target datalayout',1)[0].splitlines()[4:]
 bindings=sorted([r.split()[1:] for r in rows if r.startswith('; ') and len(r.split())>=7])
 assert len(bindings)>4 and any('u254,space1' in r for r in bindings),path
 group=re.search(r'NumThreads=\([^\n]+\)',dump)
 return dict(bindings=bindings,group=group[0] if group else None)
def verify():
 manifest=load(stage/'manifest.json')
 assert manifest==load(ev/'manifest.json')
 head=git('rev-parse','HEAD')
 assert not git('status','--porcelain')
 assert head==manifest['revision']=='3ebf188afbcecbce7f0cce92e796d2a3874000ef'
 assert manifest['psoRevision']==git('rev-parse','8edf6cd') and manifest['upstream']==git('rev-parse','9ce1d887')
 for path,commit in [('runtime.patch','8edf6cd'),('sant-vi.patch','9ce1d887')]:
  git('diff','--check',commit,'HEAD')
  git('apply','--reverse','--check',str(root/path))
  assert subprocess.check_output(['git','-C',root/'src','diff','--binary',commit,'HEAD'])==(root/path).read_bytes()
 assert git('diff','--name-only','8edf6cd','HEAD','--','Cargo.lock','crates/larp-shader','crates/larp-gpu/src/pipeline','crates/larp-gpu/src/pipeline.rs',*['crates/larp-gpu/src/'+f+'.rs' for f in ['xess','xefg','dlss','dlssfg','pager','mips','streamline','shader_cache','queue']])==''
 built=Path(manifest['build'])
 files={f['name']:f['sha256'] for f in manifest['files']}
 assert len(files)==190 and set(files)=={p.relative_to(stage).as_posix() for p in stage.rglob('*') if p.is_file() and p!=stage/'manifest.json'}
 assert all(sha(stage/p)==h for p,h in files.items())
 changes=sorted([p for p,h in files.items() if sha(ref/p)!=h])
 assert changes==sorted(manifest['changes']) and len(changes)==7
 assert sha(stage/'bin/vodka.exe')==sha(built/'vodka.exe')=='BCB9D90FD6D254D0CA1E802DF93D7E76CB5C63E5D76A43B6BD5114D98EEBAD5E'
 pe=(stage/'bin/vodka.exe').read_bytes()
 assert pe[:2]==b'MZ' and pe[struct.unpack_from('<I',pe,60)[0]:][:6]==b'PE\0\0d\x86'
 markers={k:pe.find(k.encode()) for k in ['LARP_PSO_AHEAD','LARP_PSO_READ_AHEAD','LARP_RT_INDEXED','LARP_TABLE_PAGES','LARP_CARD_HEAPS','Sant-VI RT: indexed FP32','Sant-VI: list-local descriptor pages','Sant-VI DEFAULT buffer heaps','LARP_XESS_FG','LARP_XESS_PATH','LARP_TITLE_PRESENT_RAW']}
 assert min(markers.values())>0 and not any(x in pe for x in [b'RTROW',b'COMBROW',b'HEAPROW',b'SANT_FIXTURE',b'RESROW'])
 deps=(built/'vodka.d').read_text().replace('\\','/')
 for name in ('host/table_page.rs','rt/vertex.hlsli','heaps.rs','rt.rs','shader_replace.rs','pipeline/make/ahead.rs','pipeline/blobs/stage.rs'):assert 'larp-gpu/src/'+name in deps
 for name in ('rt/gpu_test.rs','rt/composed.rs','rt/residency.rs','heaps/replay.rs','pipeline/replay.rs'):assert 'larp-gpu/src/'+name not in deps
 abi={}
 for p in changes:
  if p.endswith('.dxil'):
   name=Path(p).name
   assert sha(stage/p)==sha(built/'shader-replace'/name)==sha(root/'reader-dxil'/name)
   a=get_abi(ref/p);b=get_abi(stage/p)
   assert a==b,(p,a,b)
   abi[name]=dict(**b,sha256=sha(stage/p),dxbc=(stage/p).read_bytes()[4:20].hex())
 assert len(abi)==6
 intel={p.name:sha(p).lower() for p in Path(manifest['common']['LARP_XESS_PATH']).glob('*.dll')}
 assert intel==load(root.parent/'pso-20261211/evidence/verified.json')['intel']
 assert sha(ssd/'runtime-qa1.exe')==(ev/'test.sha256').read_text().strip()
 assert manifest['candidateOnly']['LARP_CARD_HEAPS']=='ends128' and manifest['candidateOnly']['LARP_TABLE_PAGES']=='staged' and manifest['candidateOnly']['LARP_RT_INDEXED']=='1'
 qa=root/'logs/runtime-qa1-20261211-184912.log'
 heaps=root/'logs/run-Heaps-20261211-185525-588-20261211-185525.log'
 assert '282 passed; 0 failed; 19 ignored' in qa.read_text(encoding='utf8')
 assert '141 passed; 0 failed' in next((root/'logs').glob('run-Build-20261211-185026-005-*.log')).read_text(encoding='utf8')
 out=collect(qa,heaps)
 assert out==load(ev/'results.json')
 series=ev/'run-Pairs-20261211-185226-701'
 pairs=load(series/'pairs.json')
 assert len(pairs)==8 and all(r['order']==('AB' if i%2==0 else 'BA') and r['A']['hash']==r['B']['hash'] for i,r in enumerate(pairs))
 for i,pair in enumerate(pairs):
  for arm in ['A','B']:
   raw=(series/f'{i}-{arm}.txt').read_text(encoding='utf8')
   assert 'rebar=true supported=true' in raw and 'busy=true' in raw and '1 passed; 0 failed' in raw
   rows=[l.split() for l in raw.splitlines() if l.startswith('COMBROW ')]
   assert len(rows)==108 and all(r[-1]==pair[arm]['hash'] for r in rows)
   values=[r for r in rows if r[2]==('0' if arm=='A' else '5')]
   assert sorted(int(r[1]) for r in values)==list(range(1,19))
   for n,j,u in [('allocate_us',3,1),('table_us',4,1),('locks',5,1),('page_KiB',6,1024),('record_us',7,1),('rt_us',8,1),('fence_us',9,1),('local_MiB',10,2**20),('shared_MiB',11,2**20)]:
    assert median(float(r[j])/u for r in values)==pair[arm][n]
 assert load(series/'paired.json')=={name:delta([r['A'][name] for r in pairs],[r['B'][name] for r in pairs]) for name in pairs[0]['A'] if name!='hash'}
 psos=[(series/('psos-'+a+'.txt')).read_text() for a in ['0','1']]
 assert all('1 passed; 0 failed' in s for s in psos) and len({re.search(r' hash=([0-9a-f]{64})',s)[1] for s in psos})==1
 return dict(head=head,source_audit=check(),manifest=sha(stage/'manifest.json'),release=sha(stage/'bin/vodka.exe'),test=sha(ssd/'runtime-qa1.exe'),files=len(files),changes=changes,readers=abi,intel=intel,markers=markers,analysis_cases=len(out),patch=sha(root/'runtime.patch'),full_patch=sha(root/'sant-vi.patch'))
if __name__=='__main__':print(json.dumps(verify(),indent=2))


