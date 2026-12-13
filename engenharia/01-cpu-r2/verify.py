import hashlib,json,os,subprocess,zipfile,re,sys,tempfile
from pathlib import Path
W=Path(__file__).resolve().parent
os.chdir(W)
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
ui=git('rev-parse','2a56c7d')
accepted=git('rev-parse','dfc0502')
archive=git('rev-parse','16f9076')
assert head=='ed6e32966383067ad6b8753065082a1a40dc76cf'
assert git('rev-parse',ui+'^')==initial and git('rev-parse',head+'^')==ui
assert not git('diff','--name-only',initial,ui,'--','crates/larp-gpu')
assert git('diff','--name-only',ui,head).splitlines()==['crates/larp-gpu/src/descriptor/'+f+'.rs' for f in ['host','stage']]
# Compute the expected tree by replaying the accepted patch straight from the audited commit.
with tempfile.TemporaryDirectory(dir=W/'temp') as tmp:
 env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/'index'),GIT_OPTIONAL_LOCKS='0',TEMP=tmp,TMP=tmp)
 git('read-tree',ui,env=env)
 patch=subprocess.check_output(['git','-C','src','diff','--binary',accepted+'^',accepted])
 subprocess.run(['git','-C','src','apply','--cached','-'],env=env,input=patch,check=True)
 assert git('write-tree',env=env)==git('rev-parse','HEAD^{tree}')
same={}
for name in ['queue','list/thin','descriptor','renderopt','cardzones','host','lib','heapfeed','descriptor/stage','descriptor/host']:
 path='crates/larp-gpu/src/'+name+'.rs'
 raw=subprocess.check_output(['git','-C','src','show',head+':'+path])
 if name.startswith('descriptor/'):
  original=subprocess.check_output(['git','-C','src','show',initial+':'+path])
  # Compare the whole prefix containing Made, change marking and buffer_changes.
  if name=='descriptor/host':
   delim=b'pub(super) fn null_for('
   assert raw.split(delim)[0]==original.split(delim)[0]
   same[name+' (prefix)']=digest(raw.split(delim)[0])
 else:
  assert git('rev-parse',head+':'+path)==git('rev-parse',initial+':'+path)
  same[name]=digest(raw)
for folder,ref in [('../01-cpu/src',archive),('lab','e45eed76d986e9ba9c02b23d265d07e1f5ff79c6')]:
 assert subprocess.check_output(['git','-C',folder,'rev-parse','HEAD']).decode().strip()==ref
 assert not subprocess.check_output(['git','-C',folder,'status','--porcelain'])
assert git('rev-parse','e45eed7^^')==archive
prior=Path('../01-cpu')
listing=prior/'SHA256SUMS.txt'
assert sha(listing)=='a5bf05b3b28b33a0f06cc780019ff1c1f3cc5f87c734c62bcfa27e2d4876c89e'
lines=listing.read_text('utf8').splitlines()
assert len(lines)==330
for line in lines:
 h,f=line.split('  ',1)
 assert sha(prior/f)==h,f
print('git',head,len(files),flush=True)
# Revert each commit in a private index and apply it again. No checkout.
patches=Path('patches');patches.mkdir(exist_ok=True)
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
Path('evidence/rollback.json').write_text(json.dumps(proof,indent=2))
labrev=git('rev-parse','e45eed7')
with tempfile.TemporaryDirectory(dir=W/'temp') as tmp:
 env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/'index'),GIT_OPTIONAL_LOCKS='0',TEMP=tmp,TMP=tmp)
 git('read-tree',labrev,env=env)
 for reverse,target in [(True,archive),(False,labrev)]:
  git('apply','--cached','--whitespace=nowarn',*(['--reverse'] if reverse else []),str((patches/'lab.patch').resolve()),env=env)
  assert git('write-tree',env=env)==git('rev-parse',target+'^{tree}')
if '--rollback' in sys.argv:sys.exit()
for name,checksum in b['artifacts'].items():assert sha(base/name)==checksum
exe=Path('target/release/vodka.exe')
image=exe.read_bytes()
assert ('sant-01-'+head).encode() in image
for token in (b'LARP_S01_FEED',b'LARP_S01_SLOT_BITS',b'fold64',b'S01R2 gap',b'S01 graphics gap'):
 assert token not in image,token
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
 dest=Path('bin')/head[:7]
 dest.mkdir(exist_ok=True,parents=True)
 (dest/'resident.s3').write_bytes(z.read('Jogar/resident.s3'))
assert len(originals)==177
r=Path('src/target/shader-replace')
current={p.relative_to(r).as_posix():sha(p) for p in r.rglob('*') if p.is_file()}
assert originals==current,[k for k in originals.keys()|current.keys() if originals.get(k)!=current.get(k)][:8]
assert sha('temp/offline-plan/resident.s3')==plan
expected=Path('../../fase32-20261212/offline-plan')
sel={p.name:sha(p) for p in Path('temp/offline-plan').glob('selected-*.txt')}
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
for log in [*Path('logs').glob('checks-*-bits*.log'),*Path('logs').glob('checks-mesh*.log'),Path('logs/checks-pins.log'),Path('logs/checks-catalog.log'),Path('logs/ui.log'),Path('logs/launcher.log')]:
 s=log.read_text('utf-8-sig',errors='replace')
 m=re.search(r'test result: ok\. (\d+) passed; 0 failed',s)
 assert m and int(m[1])>0,log
 logs[log.name]=int(m[1])
assert len(logs)==20 and 'hidden_camera_keeps' in Path('logs/ui.log').read_text() and 'camera_is_private' in Path('logs/launcher.log').read_text()
for m in ['0','1','fold64']:
 for feed in ('0','1'):
  for bits in ['0','1']:
   s=Path('logs/checks-'+m+'-'+feed+'-bits'+bits+'.log').read_text('utf8',errors='replace')
   assert logs['checks-'+m+'-'+feed+'-bits'+bits+'.log']==102
   for test in ['s01_old_srv','s32_cross_chunk','rejects_a_cut','range_filter_seqcst']:assert test in s,test
for lab in ('0','1'):
 p=Path('logs/lab-'+lab+'.log')
 text=p.read_text('utf8')
 assert 'test result: ok. 7 passed; 0 failed' in text,text[-700:]
 for test in ('s01_bounds','s01_auxiliary','s01_heap_repeat','s01_membership','s01_slot_identity','s01_slot_rewrites'):
  assert test in text
for opt in ['absent','0','1','on','fold64','invalid']:
 assert ' ok' in Path('logs/flag-'+opt+'.log').read_text()
inputs={str(p):sha(p) for p in [base/'BASELINE.json',*Path('../auditoria-32-20261212').glob('*.csv'),*Path('../../fase3-20261212/evidence').glob('*linked.json'),*prior.glob('temp/s3-*/*'),*prior.glob('evidence/s3-*'),listing,Path('../PROMPT-01-CPU.md'),Path('../PLANO-DESEMPENHO.md'),Path('../auditoria-01-16f9076/AUDITORIA.md'),*expected.glob('*'),Path('../../parecer-32-20261212/evidencias.json')] if p.is_file()}
old=json.loads((prior/'evidence/verified.json').read_text('utf8'))
for rel,hashcode in old['inputs'].items():
 if Path(rel).parts[0]=='temp':assert inputs[str(prior/rel)]==hashcode
for name in ('B','UI2','UIW','U','I'):
 f=Path('../auditoria-32-20261212')/name/'play.err'
 inputs[str(f)]=sha(f)
assert not set(git('diff','--name-only',archive,head).splitlines()) ^ {'crates/larp-gpu/src/'+name+'.rs' for name in ['cardzones','descriptor/host','descriptor/host/slots','feedprobe','lib','list/thin','queue','renderopt']}
assert logs['ui.log']==7 and logs['launcher.log']==9
assert all(v==1 for k,v in logs.items() if 'mesh' in k or 'pins' in k or 'catalog' in k)
result=dict(archive=archive,archive_verified=len(lines),unchanged=same,lab=git("rev-parse","e45eed7"),head=head,tree=git('rev-parse','HEAD^{tree}'),branch=git('branch','--show-current'),baseline=b,entry=initial,commits=commits,changes=files,tests=logs,exe=sha(exe),shaders=current,plan=plan,selection=sel,inputs=inputs)
Path('evidence/verified.json').write_text(json.dumps(result,indent=2))
print('checks',logs,'exe',sha(exe),'plan',plan,'shaders',len(current))

