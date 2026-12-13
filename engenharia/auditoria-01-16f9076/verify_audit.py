import hashlib,json,os,subprocess,zipfile,re,sys,tempfile
from pathlib import Path
W=Path(__file__).resolve().parent
os.chdir(W.parent/'01-cpu')
base=Path('../baseline-0175fa2')
b=json.loads((base/'BASELINE.json').read_text('utf-8-sig'))
initial=b['commit']
assert initial=='0175fa27aa00da84991a54cf769c4db64be707a0'
def git(*args,env=None):
 return subprocess.check_output(['git','-C','src',*args],env=env).decode().strip()
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(data):return hashlib.sha256(data).hexdigest()
assert not git('status','--porcelain')
head=git('rev-parse','HEAD')
assert git('merge-base',head,initial)==initial
assert git('rev-parse',initial+'^{tree}')==b['tree']
files=git('diff','--name-only',initial,head).splitlines()
for f in files:
 if f.startswith('crates/larp-gpu/'):
  assert f.removeprefix('crates/larp-gpu/src/') in ('lib.rs','feedprobe.rs','queue.rs','list/thin.rs','descriptor/host.rs','descriptor/host/slots.rs','descriptor/stage.rs','cardzones.rs','renderopt.rs')
 assert not re.search(r'(^shaders/|/larp-shader/|/pipeline/|/larp-pipeline/|/rt/|/watch/|/heapfeed|/mips|/texevents|/descriptor\.rs$|/host\.rs$|/queue\.rs$)',f) or f.endswith(('descriptor/host.rs','src/queue.rs')),f
print('git',head,len(files),flush=True)
# Revert each commit in a private index and apply it again. No checkout.
patches=(W/'patches');patches.mkdir(exist_ok=True)
commits=git('rev-list','--reverse',initial+'..'+head).splitlines()
proof=[]
with tempfile.TemporaryDirectory(dir=W/'temp') as tmp:
 env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/'index'),GIT_OPTIONAL_LOCKS='0',TEMP=tmp,TMP=tmp)
 git('read-tree',head,env=env)
 for rev in commits:
  path=patches/(rev+'.patch')
  path.write_bytes(subprocess.check_output(['git','-C','src','diff','--binary',rev+'^',rev]))
 for back in (True,False):
  for rev in reversed(commits) if back else commits:
   git('apply','--cached','--whitespace=nowarn',*(['--reverse'] if back else []),str((patches/(rev+'.patch')).resolve()),env=env)
   tree=git('write-tree',env=env)
   assert tree==git('rev-parse',rev+('^' if back else '')+'^{tree}')
   proof.append(dict(commit=rev,reverse=back,tree=tree,patch=sha(patches/(rev+'.patch'))))
assert proof[len(commits)-1]['tree']==b['tree']
Path(W/'evidence/rollback.json').write_text(json.dumps(proof,indent=2))
if '--rollback' in sys.argv:sys.exit()
for name,checksum in b['artifacts'].items():assert sha(base/name)==checksum
exe=Path('target/release/vodka.exe')
assert ('sant-01-'+head).encode() in exe.read_bytes()
with zipfile.ZipFile(base/'controle-01.zip') as z:
 assert len(z.namelist())==b['control_files']
 assert digest(z.read('Jogar/bin/vodka.exe'))==b['exe']
 assert json.loads(z.read('Jogar/manifesto.json'))['perfis']['01']==b['profile']
 for n in z.namelist():
  if n.endswith(('.cmd','.ps1','.ini','.txt','.json','.md')):
   assert not re.search(rb'first[ _-]?person|primeira pessoa',z.read(n),re.I),n
 prefix='Jogar/bin/shader-replace/'
 originals={n[len(prefix):]:digest(z.read(n)) for n in z.namelist() if n.startswith(prefix)}
 plan=digest(z.read('Jogar/resident.s3'))
 dest=(W/'bin')/head[:7]
 dest.mkdir(exist_ok=True,parents=True)
 (dest/'resident.s3').write_bytes(z.read('Jogar/resident.s3'))
assert len(originals)==177
r=Path('src/target/shader-replace')
current={p.relative_to(r).as_posix():sha(p) for p in r.rglob('*') if p.is_file()}
assert originals==current,[k for k in originals.keys()|current.keys() if originals.get(k)!=current.get(k)][:8]
assert sha('temp/offline-plan/resident.s3')==plan
expected=Path('../../fase32-20261212/offline-plan')
sel={p.name:sha(p) for p in Path(W/'temp/offline-plan').glob('selected-*.txt')}
assert len(sel)==21 and sel=={p.name:sha(p) for p in expected.glob('selected-*.txt')}
# No launch or publishing. Keep an immutable-by-convention copy of the build for audit.
from shutil import copyfile
copyfile(exe,dest/'vodka.exe')
assert sha(exe)==sha(dest/'vodka.exe')
for sub in ('launcher/src','launcher/src-tauri/src/bindings.rs','README.md','CHANGELOG.md'):
 path=Path('src')/sub
 for p in [path] if path.is_file() else path.rglob('*'):
  if p.suffix in ('.ts','.tsx','.rs','.md','.vue'):
   assert not re.search('first[ _-]?person|primeira pessoa|第一人称',p.read_text('utf8'),re.I),p
for p in ('src/crates/larp-hle/src/settings/menu.rs','src/crates/larp-game/src/settings.rs'):
 assert not re.search('first[ -]person|primeira pessoa|F7 also','\n'.join(l for l in Path(p).read_text('utf8').splitlines() if not l.strip().startswith('//')),re.I)
logs={}
for log in [*Path(W/'logs').glob('checks-*-bits*.log'),*Path(W/'logs').glob('checks-mesh*.log'),Path(W/'logs/checks-pins.log'),Path(W/'logs/checks-catalog.log'),Path(W/'logs/ui.log'),Path(W/'logs/launcher.log')]:
 s=log.read_text('utf-8-sig',errors='replace')
 m=re.search(r'test result: ok\. (\d+) passed; 0 failed',s)
 assert m and int(m[1])>0,log
 logs[log.name]=int(m[1])
assert len(logs)==20 and 'hidden_camera_keeps' in Path(W/'logs/ui.log').read_text() and 'camera_is_private' in Path(W/'logs/launcher.log').read_text()
for m in ['0','1','fold64']:
 for feed in ('0','1'):
  for bits in ['0','1']:
   s=(W/('logs/checks-'+m+'-'+feed+'-bits'+bits+'.log')).read_text('utf8',errors='replace')
   for test in ['s01_membership','s01_slot_rewrites','s01_bounds','s01_old_srv','s01_slot_identity','s32_cross_chunk','rejects_a_cut','range_filter_seqcst']:assert test in s,test
for opt in ['absent','0','1','on','fold64','invalid']:
 assert ' ok' in (W/('logs/flag-'+opt+'.log')).read_text()
inputs={str(p):sha(p) for p in [base/'BASELINE.json',*Path('../auditoria-32-20261212').glob('*.csv'),*Path('../../fase3-20261212/evidence').glob('*linked.json'),*Path('temp').glob('s3-*/*'),*expected.glob('*'),Path('../../parecer-32-20261212/evidencias.json')] if p.is_file()}
result=dict(head=head,tree=git('rev-parse','HEAD^{tree}'),branch=git('branch','--show-current'),baseline=b,entry=initial,commits=commits,changes=files,tests=logs,exe=sha(exe),shaders=current,plan=plan,selection=sel,inputs=inputs)
Path(W/'evidence/verified.json').write_text(json.dumps(result,indent=2))
print('checks',logs,'exe',sha(exe),'plan',plan,'shaders',len(current))


