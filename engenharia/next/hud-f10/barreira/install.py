from pathlib import Path
import json,os,hashlib,subprocess,tempfile,sys
work=Path(__file__).resolve().parent
logs=work/'logs'
backup=work/'backup-e85be237'
root=Path('C:/Sant-VI-dev/Sant-VI-Next')
launcher=Path('C:/Users/joaop/Projetos/Lancador')
source=work.parents[1]/'src'
binpath=root/'bin/SantVi.exe'
build=root/'suporte/build.json'
cat=launcher/'versoes.json'
matrix=launcher/'capacidades-builds.json'
manifest=root/'partida/cache/pipelines/blobs/warm-manifest-v1.bin'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(x,compact=False):return (json.dumps(x,indent=None if compact else 2,ensure_ascii=False,separators=(',',':') if compact else None)+'\n').encode()
def git(*args):return subprocess.check_output(['git',*args],cwd=source,text=True).strip()
def pwsh(*args):return subprocess.check_output(['pwsh','-NoProfile',*map(str,args)],cwd=launcher).decode('utf-8-sig')
def idle():pwsh('-Command',"if(Get-Process -Name 'Sant Launcher',Vereda,lancador,SantVi,vodka,game_scarlett_master -ErrorAction Ignore){exit 1}")
def replace(p,data):
 assert p.resolve(strict=True)==p and p.stat().st_nlink==1
 with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as fp:
  fp.write(data);fp.flush();os.fsync(fp.fileno())
 os.replace(fp.name,p)
assert __debug__
old='e85be237c220e82423ff42d78a34ac4f590401d2'
new=git('rev-parse','HEAD')
assert git('rev-parse','HEAD^')==old and not git('status','--porcelain')
assert set(git('diff','--name-only',old,new).splitlines())=={'crates/larp-gpu/src/host.rs','crates/larp-gpu/src/host/present_barriers.rs'}
assert (logs/'build-id.txt').read_text().strip()=='sant-next-'+new
idx=read(backup/'index.json')
initial=read(logs/'before.json')
ini=Path(initial['settings'])
assert initial['build']==old and initial['cacheShadersPreparado'] and initial['manifestoAnteriorEncontrado']
for path,name in [(binpath,'bin/SantVi.exe'),(build,'suporte/build.json'),(cat,'launcher/versoes.json'),(matrix,'launcher/capacidades-builds.json'),(manifest,'warm-manifest-v1.bin'),(ini,'settings.ini')]:
 assert sha(path)==sha(backup/name)==idx[name],path
meta=read(build)
for k,h in meta['files'].items():assert sha(root/k)==h,k
assert meta['commit']==old and meta['files']['bin/SantVi.exe']==sha(binpath)
assert 'Matched 94511 entries' in (logs/'proof-before.log').read_text()
assert (logs/'sha-before.txt').stat().st_size>5000000
for opt in '01':
 for prefix in ['d3d12','compositor-new','agility-new']:
  txt=(logs/f'{prefix}-{opt}.log').read_text()
  assert 'test result: ok.' in txt and 'planes + overlay: emitted=[true, false, true] Close=Ok(())' in txt
 assert '0x80070057' in (logs/f'agility-old-{opt}.log').read_text()
rows=read(cat)
entry,=[e for e in rows if e['id']=='sant-vi-next']
assert entry['commit']==old and entry['sha256'].lower()==sha(binpath) and Path(entry['exe'])==binpath
caps=read(matrix);fresh=read(logs/'caps.json')
assert all(fresh[k]==v for k,v in caps['builds'][old].items() if k!='sources')
assert caps['installed']['sant-vi-next']['commit']==old
idle()
if '--check' in sys.argv:print('backup, layout, test receipts, metadata verified');sys.exit()
assert 'Finished ' in (logs/'release.log').read_text()
payload=(root.parent/'Next-build/target/release/SantVi.exe').read_bytes()
assert ('VODKA-BUILD-ID:sant-next-'+new+';').encode() in payload
digest=hashlib.sha256(payload).hexdigest()
meta['files']['bin/SantVi.exe']=digest
meta['commit']=entry['commit']=caps['installed']['sant-vi-next']['commit']=new
entry['sha256']=digest.upper()
caps['builds'][new]=fresh
updates={binpath:payload,build:dump(meta),matrix:dump(caps,True),cat:dump(rows)}
originals={p:p.read_bytes() for p in updates}
expect=initial|dict(build=new)
done=[]
try:
 for path,data in updates.items():
  idle()
  assert path.read_bytes()==originals[path]
  replace(path,data);done.append(path)
  assert path.read_bytes()==data
 for name,command in [('launcher',['jogar-versao.ps1','-Versao','sant-vi-next']),('direct',['jogar-sant-vi-next.ps1','-Config',build]),('dispatch',['executar-procedimento.ps1','-Script',launcher/'jogar-sant-vi-next.ps1','-Config',build,'-Console',initial['console']])]:
  raw=pwsh('-File',*command,'-Seco')
  plan=json.loads(raw[raw.index('{'):])
  (logs/f'{name}.json').write_bytes(dump(plan))
  assert plan==expect,[k for k in plan if plan[k]!=expect.get(k)]
 result=json.loads(subprocess.check_output([str(root/'Jogar Sant-VI Next.cmd'),'--dry-run'],cwd=root))
 assert result['build']==new and result['play'][0]==str(binpath) and not result['cold']
 (logs/'standalone.json').write_bytes(dump(result))
 assert sha(ini)==idx['settings.ini'] and sha(manifest)==idx['warm-manifest-v1.bin']
 assert sha(binpath)==digest and read(build)['epoch']==read(backup/'suporte/build.json')['epoch']
 receipt=dict(commit=new,previous=old,sha256=digest,profile=sha(ini),manifest=sha(manifest),dry=True)
 (logs/'installed.json').write_bytes(dump(receipt));print(receipt)
except BaseException:
 idle()
 for path in reversed(done):
  if path.read_bytes()==updates[path]:replace(path,originals[path])
 raise
