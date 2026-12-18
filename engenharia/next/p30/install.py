import hashlib, json, os, sys, subprocess as sp, tempfile, datetime
from pathlib import Path
base = Path(__file__).resolve().parent
src = base/'a'
root = Path('C:/Sant-VI-dev/Sant-VI-Next')
launcher = Path('C:/Users/joaop/Projetos/Lancador')
binary = root/'bin/SantVi.exe'
build = root/'suporte/build.json'
catalog = launcher/'versoes.json'
matrix = launcher/'capacidades-builds.json'
files = {binary:'bin/SantVi.exe', build:'suporte/build.json', catalog:'launcher/versoes.json', matrix:'launcher/capacidades-builds.json'}
backup = base/'backup-f72e1d67'
old = 'f72e1d67eeed1293cc0e14d2860df937753902bc'
old_hash = '4097a4475d8688bbb9eea65c5a4136e08c83ec44d155b2861d85c16795aa50ea'
epoch = 'fc5428efd7f7525f76cfb4c1fe28811e431af65a51c1b4912315d07bfccc2f5c'
assert __debug__
def sha(data):return hashlib.sha256(data).hexdigest()
def read(p):return json.loads(p.read_bytes())
def dump(o,compact=False):
 return (json.dumps(o,ensure_ascii=False,indent=None if compact else 2,separators=(',',':') if compact else None)+ ('\r\n' if compact else '\n')).encode()
def atomic(p,data):
 assert p.resolve(strict=True)==p and p.stat().st_nlink==1
 with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
  f.write(data)
  f.flush()
  os.fsync(f.fileno())
 os.replace(f.name,p)
def git(*args):return sp.check_output(['git',*args],cwd=src,text=True).strip()
def idle():
 sp.run(['pwsh','-NoProfile','-Command','if (Get-Process vodka,SantVi,game_scarlett_master -ErrorAction Ignore){exit 1}'],check=True)
def plan(raw):
 text=raw.decode('utf-8-sig')
 return json.loads(text[text.index('{'):])
def dry(tag):
 cmd=['pwsh','-NoProfile','-File',str(launcher/'jogar-sant-vi-next.ps1'),'-Config',str(build),'-Console','series-s','-Modo','seco']
 r=sp.run(cmd,cwd=launcher,stdout=sp.PIPE,stderr=sp.STDOUT)
 (base/(tag+'.json')).write_bytes(r.stdout)
 print('dry',tag,r.returncode,flush=True)
 r.check_returncode()
 return plan(r.stdout)
def check(meta):
 for name,digest in meta['files'].items():
  if name!='bin/bindings.ini':assert sha((root/name).read_bytes())==digest,name
assert sys.argv[1] in ('backup','install')
if sys.argv[1]=='backup':
 assert sha(binary.read_bytes())==old_hash and read(build)['commit']==old
 backup.mkdir()
 index={}
 for p,name in files.items():
  target=backup/name
  target.parent.mkdir(parents=True,exist_ok=True)
  data=p.read_bytes()
  target.write_bytes(data)
  assert target.read_bytes()==data
  index[name]=sha(data)
 (backup/'index.json').write_bytes(dump(index))
 print(index)
 sys.exit()
index=read(backup/'index.json')
originals={p:(backup/name).read_bytes() for p,name in files.items()}
for p,name in files.items():
 assert sha(originals[p])==index[name] and p.read_bytes()==originals[p],name
assert sha(originals[binary])==old_hash
new=git('rev-parse','HEAD')
assert git('branch','--show-current')=='sant/p30' and git('status','--porcelain')==''
git('merge-base','--is-ancestor',old,new)
assert not git('diff','--name-only',old,new,'--','crates/larp-shader','shaders','crates/larp-formats','crates/larp-gpu/src/shader_replace.rs','crates/larp-gpu/src/pipeline/host.rs')
assert (base/'build-id.txt').read_text().strip()=='sant-next-'+new
assert 'exit=0 ' in (base/'release-state.txt').read_text()
suite=(base/'suite-state.txt').read_text()
assert suite.startswith(new+' ') and 'proof exit=0 ' in suite
assert all(pkg+' exit=0 ' in suite for pkg in ('larp-gpu','larp-hle','larp-loader','larp-game'))
assert 'Finished ' in (base/'release.log').read_text(encoding='utf-8',errors='replace')
for pkg in ('larp-gpu','larp-hle','larp-loader','larp-game'):
 log=(base/f'final-{pkg}-test.log').read_text(encoding='utf-8',errors='replace')
 assert 'test result: ok.' in log and 'FAILED' not in log and 'error: test failed' not in log,pkg
proof=(base/'proof.log').read_text(encoding='utf-8',errors='replace')
assert 'Verified f72e1d67 identity' in proof and 'written by: f72e1d67' in proof and 'Matched 94623 entries' in proof and 'test result: ok.' in proof
manifest=root/'partida/cache/pipelines/blobs/warm-manifest-v1.bin'
warm=(base/'warm-before.sha256').read_text().strip()
assert sha(manifest.read_bytes())==warm
exe=(base/'release-target/release/SantVi.exe').read_bytes()
assert ('VODKA-BUILD-ID:sant-next-'+new+';').encode() in exe
meta=read(build)
assert meta['commit']==old and meta['epoch']==epoch and meta['files']['bin/SantVi.exe']==old_hash
check(meta)
meta['commit']=new
meta['files']['bin/SantVi.exe']=sha(exe)
rows=read(catalog)
entry,=[e for e in rows if e['id']=='sant-vi-next']
assert entry['commit']==old and entry['sha256'].lower()==old_hash and Path(entry['exe'])==binary
entry.update(commit=new,sha256=sha(exe).upper(),data=datetime.date.today().isoformat())
caps=read(matrix)
assert caps['installed']['sant-vi-next']['commit']==old
caps['installed']['sant-vi-next']['commit']=new
caps['builds'][new]=caps['builds'][old]
expected=plan((base/'planned.json').read_bytes())
assert expected['build']==old and expected['cacheShadersPreparado'] and expected['manifestoAnteriorEncontrado']
expected['build']=new
updates={binary:exe,build:dump(meta),matrix:dump(caps,True),catalog:dump(rows)}
touched=[]
try:
 idle()
 for p,data in updates.items():
  assert p.read_bytes()==originals[p],p
  atomic(p,data)
  touched.append(p)
  assert p.read_bytes()==data
 actual=dry('installed-dry')
 assert actual==expected,[k for k in set(actual)|set(expected) if actual.get(k)!=expected.get(k)]
 check(read(build))
 assert sha(manifest.read_bytes())==warm
 assert all(p.read_bytes()==data for p,data in updates.items())
 result=dict(commit=new,sha256=sha(exe),dry=0,backup=str(backup),epoch=epoch,warm_entries=94623,warm_manifest_sha256=warm)
 (base/'installed.json').write_bytes(dump(result))
 print(result)
except BaseException:
 for p in reversed(touched):
  if p.read_bytes()==updates[p]:atomic(p,originals[p])
 assert all(p.read_bytes()==originals[p] for p in files)
 dry('restored-dry')
 raise
