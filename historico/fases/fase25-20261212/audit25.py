"""Read-only assurance for the runtime, post-R4 reference and two private folders.
Only the dedicated test runner, compiler disassembler and dry launcher are invoked."""
from pack25 import *
from training import digest
import sys,struct,re,tempfile
sys.path.insert(0,str(base))
import estado
ev=root/'evidence'
def tree(r):
 check(r)
 result={}
 def fail(e):raise e
 for d,dirs,files in os.walk(r,onerror=fail):
  for n in dirs+files:check(Path(d)/n)
  for n in files:
   p=Path(d)/n
   assert p.stat().st_nlink==1,p
   result[p.relative_to(r).as_posix()]=sha(p)
 return dict(sorted(result.items()))
def sums(h):return ''.join(v+'  '+k+'\n' for k,v in sorted(h.items()))
def drs():
 before=load(f2/'evidence/drs-before.json')
 assert {Path(d['Path']) for d in before}==set(Path('C:/ProgramData/NVIDIA Corporation/Drs').glob('nvdrsdb*.bin'))
 for d in before:assert sha(Path(d['Path']))==d['Hash'].lower()
 return before
def reference():
 assert sums(tree(ref))==(f2/'evidence/AB.sha256').read_text(encoding='utf8')
 assert sha(ref/'estado.json')==sha(base/'estado.json')=='12e39879877923884be573a0f061a646eb6c7d2664b45a6872220747363acee0'
 pin=load(base/'estado.json')
 assert estado.inventory(estado.source)==pin
 n=v=0
 for rel in pin:
  if rel.startswith('cache/pipelines/blobs/'):
   b=(estado.source/rel).read_bytes()
   assert b[:8]==b'VICBLOB1' and int.from_bytes(b[8:16],'little')==len(b)-32 and digest(b[32:])[:32]==b[16:32].hex()
   n+=1
  if rel.startswith('cache/shaders/'):
   with (estado.source/rel).open('rb') as f:assert f.read(4)==b'VSH1'
   v+=1
 assert n==3736 and v==25946 and len(pin)==29712
 assert sha(estado.source.parent/'candidata/manifest.json')=='e82a381fe6767975006342d080b892f0325e07d6ac3190f745b723da5e4129b9'
 return dict(blobs=n,translations=v,total=len(pin),base_sha256=sha(base/'estado.json'),f2_images=len(tree(ref)),drs=drs())
def source():
 git('merge-base','--is-ancestor',control,rev)
 assert not git('status','--porcelain') and not git('rev-list','--merges',control+'..HEAD')
 git('diff','--check',control,'HEAD')
 assert not git('diff','--name-only',control,'HEAD','--','Cargo.lock','crates/larp-shader','shaders','crates/larp-gpu/src/host/table_page.rs',*['crates/larp-gpu/src/'+k+'.rs' for k in ['shader_cache','xess','xefg','dlss','dlssfg','pager','cardmem','streamline','shader_replace','rt']])
 tr=src/'crates/larp-shader'
 hashes=tree(tr)
 assert hashes==tree(f2/'src/crates/larp-shader') and len(hashes)==62
 for rel in hashes:
  b=(tr/rel).read_bytes()
  assert b'\n' in b and b'\n' not in b.replace(b'\r\n',b''),rel
 assert b'budget / 16' in (src/'crates/larp-gpu/src/cardmem.rs').read_bytes()
 assert b'const BLOCK_COMPACT: u64 = 32 << 20;' in (src/'crates/larp-gpu/src/texheap.rs').read_bytes()
 folder=root/'patches'/rev[:12]
 patch=folder/'fase25.patch'
 write(patch,git('diff','--binary',control,'HEAD'))
 git('apply','--check','--reverse',str(patch))
 with tempfile.TemporaryDirectory(dir=root/'temp') as tmp:
  env={**os.environ,'GIT_INDEX_FILE':str(Path(tmp)/'test.index')}
  sp.check_call(['git','-C',src,'read-tree',control],env=env)
  sp.check_call(['git','-C',src,'apply','--check','--cached',patch],env=env)
  sp.check_call(['git','-C',src,'apply','--cached',patch],env=env)
  assert sp.check_output(['git','-C',src,'write-tree'],env=env).strip()==git('rev-parse','HEAD^{tree}').strip()
 write(folder/'serie.mbox',git('format-patch','--stdout','--binary','--no-signature',control+'..HEAD'))
 write(folder/'commits.txt',git('log','--reverse','--format=%H %s',control+'..HEAD'))
 return dict(commit=rev,patches=tree(folder),translator=hashes)
def abi(p):
 dxc=Path('C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64/dxc.exe')
 dump=sp.check_output([dxc,'-dumpbin',p]).decode('utf8')
 rows=dump.split('; Resource Bindings:',1)[1].split('target datalayout',1)[0].splitlines()[4:]
 entries=sorted(r.split()[1:] for r in rows if r.startswith('; ') and len(r.split())>=7)
 assert len(entries)>4 and any('u254,space1' in r for r in entries),p
 return dict(threads=re.search(r'NumThreads=\([^\n]+\)',dump)[0],bindings=entries)
def shaders(m,qa):
 folder=base/'candidata/bin/shader-replace'
 stock=Path('C:/Sant-VI-dev/pso-20261211/candidata/bin/shader-replace')
 assert len(list(folder.iterdir()))==176
 assert {p.name for p in folder.iterdir()}=={p.name for p in (built/'shader-replace').iterdir()}
 for p in folder.iterdir():
  q=built/'shader-replace'/p.name
  if sha(p)!=sha(q): assert p.suffix in ('.views','.interface') and p.read_bytes().replace(b'\r\n',b'\n')==q.read_bytes().replace(b'\r\n',b'\n'),p
 rust=(src/'crates/larp-gpu/src/shader_replace.rs').read_text(encoding='utf8')
 known={h:int(d,16).to_bytes(16,'little') for h,d in re.findall(r'\(0x([0-9a-f]{16}), 0x([0-9a-f]{32})\)',rust)}
 readers={}
 for rel in m['rtReaders']:
  p=base/'candidata'/rel;k=p.name.split('.')[0]
  assert p.read_bytes()[4:20]==known[k] and sha(p)==sha(ref/'candidata'/rel)==sha(root.parent/'runtime-20261211/reader-dxil'/p.name)
  a=abi(p)
  assert a==abi(stock/p.name) and a==abi(built/'shader-replace'/p.name)
  readers[p.name]=dict(**a,sha256=sha(p),dxbc=known[k].hex())
 assert len(readers)==6
 env={k:v for k,v in os.environ.items() if not k.startswith(('LARP_','SANT_'))}
 env.update(SANT_READER_DIR=str(folder),SANT_STOCK_READERS=str(stock),LARP_NVPROFILE_READONLY='1',TMP=str(ssd/'test-temp'),TEMP=str(ssd/'test-temp'))
 assert qa.parent==ssd and qa.name!='vodka.exe' and b'indexed_package' in qa.read_bytes()
 out=sp.check_output([qa,'--exact','--ignored','--test-threads=1','shader_replace::indexed_package'],env=env)
 assert b'1 passed; 0 failed' in out
 return readers
def executable(m,qa):
 p=base/'candidata/bin/vodka.exe'
 assert sha(p)==sha(built/'vodka.exe') and sha(p)!=sha(base/'controle/bin/vodka.exe')
 pe=p.read_bytes()
 assert pe[:2]==b'MZ' and pe[struct.unpack_from('<I',pe,60)[0]:][:6]==b'PE\0\0d\x86'
 required=list(m['common'])+list(m['candidata'])+['VODKA-BUILD-ID:sant-f25-'+rev+';','LARP_TIMELINE_PATH','Sant-VI RT: indexed FP32','SANTCAT1','SANTCOST1']
 markers={x:pe.find(x.encode()) for x in required}
 assert all(i>0 for i in markers.values()),[k for k,v in markers.items() if v<1]
 excluded='SANT_FIXTURE SANT_TRACE_TEST SANT_READER_DIR SANT_STOCK_READERS SANT_HINT_MS synthetic_timeline indexed_package validate_index HEAPROW RTROW COMBROW RESROW d3d_window_boundaries texture_compaction_d3d12_replay d3d_relocate deferred_front_order d3d_scratch_growth d3d_packed_working_set d3d_tile_spare_ab fase25_submit_prep_ab'.split()
 test=qa.read_bytes()
 for s in excluded:assert s.encode() not in pe and s.encode() in test,s
 for s in ('test::test_main','libtest','SANT_BYTECODE','SANT_ROTATE_HINTS','SANT_MAP_FENCE','SANT_AFTER_FILL','SANT_PRESSURE','SANT_SALT','SANT_RACE','SANT_REJECT','SANT_MEM_BA'):assert s.encode() not in pe,s
 deps=(built/'vodka.d').read_text(encoding='utf8').replace('\\','/')
 for k in 'pipeline/make/adaptive.rs list/thin/demand.rs texheap/adaptive.rs host/scratch_fit.rs sparse/packing.rs host/table_page.rs rt/vertex.hlsli host/sendprep.rs f2.rs timeline.rs'.split():assert 'larp-gpu/src/'+k in deps,k
 for k in 'rt/gpu_test.rs rt/composed.rs rt/residency.rs heaps/replay.rs pipeline/replay.rs texheap/replay.rs sparse/relocate/test.rs list/wait_tests.rs'.split():assert 'larp-gpu/src/'+k not in deps,k
 assert 'larp-shader/tests/' not in deps
 return dict(exe=sha(p),bytes=len(pe),test=sha(qa),markers=markers,excluded=excluded,deps=sha(built/'vodka.d'))
