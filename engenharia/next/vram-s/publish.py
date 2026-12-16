from pathlib import Path as P
import json,subprocess as sp,os,sys,hashlib,tempfile
here=P(__file__).resolve().parent
src=here.parent/'src'
n=P('C:/Sant-VI-dev/Sant-VI-Next')
l=P('C:/Users/joaop/Projetos/Lancador')
exe=n.parent/'Next-build/target/release/vodka.exe'
old='47863b3350f286f562f26d5939e26cf5e8749d3d'
new='bff2f56059ff8acf1b2131ad4d9c686aecc11186'
bk=here/'backup-47863b33'
targets={'bin/vodka.exe':n/'bin/vodka.exe','suporte/build.json':n/'suporte/build.json','suporte/perfil.json':n/'suporte/perfil.json','vereda/versoes.json':l/'versoes.json','vereda/capacidades-builds.json':l/'capacidades-builds.json'}
def sha(data):return hashlib.sha256(data).hexdigest()
def load(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def dump(x):return (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
def idle():
 sp.run(['pwsh','-NoProfile','-Command','if(Get-Process Vereda,lancador,vodka,larp,game_scarlett_master,MiniXS -ErrorAction Ignore){exit 1}'],check=True)
def save(f,data):
 assert f.resolve(strict=True)==f and f.stat().st_nlink==1
 with tempfile.NamedTemporaryFile(dir=f.parent,delete=False) as t:t.write(data)
 os.replace(t.name,f)
 assert f.read_bytes()==data
def dry(command,args):
 raw=sp.check_output(['pwsh.exe','-NoProfile','-File',command,*args,'-Seco'],cwd=l).decode('utf8')
 plan=json.loads(raw[raw.index('{'):])
 assert plan['cacheShadersPreparado'] and plan['manifestoAnteriorEncontrado']
 return plan
args=['-Versao','sant-vi-next']
direct=['-Config',str(n/'suporte/build.json')]
assert __debug__
idle()
assert sp.check_output(['git','rev-parse','HEAD'],cwd=src).decode().strip()==new
assert not sp.check_output(['git','status','--porcelain'],cwd=src)
if not bk.exists():
 bk.mkdir()
 idx={}
 for name,f in targets.items():
  backup=bk/name
  backup.parent.mkdir(parents=True,exist_ok=True)
  data=f.read_bytes();backup.write_bytes(data);idx[name]=sha(data)
 (bk/'index.json').write_bytes(dump(idx))
idx=load(bk/'index.json')
orig={name:(bk/name).read_bytes() for name in targets}
assert {name:sha(b) for name,b in orig.items()}==idx
assert all(f.read_bytes()==orig[name] for name,f in targets.items())
meta=load(n/'suporte/build.json')
assert meta['commit']==old and meta['shaderCacheCommit'].startswith('bafb5076')
for key,h in meta['files'].items():assert sha((n/key).read_bytes())==h,key
profile=load(n/'suporte/perfil.json')
catalog=load(l/'versoes.json');item=next(k for k in catalog if k['id']=='sant-vi-next')
matrix=load(l/'capacidades-builds.json')
assert item['commit']==matrix['installed']['sant-vi-next']['commit']==old
cap=load(here/'caps.json')
assert cap==matrix['builds'][old], [k for k in cap if cap[k]!=matrix['builds'][old].get(k)]
matrix['builds'][new]=cap
matrix['installed']['sant-vi-next']['commit']=new
before=dry('jogar-versao.ps1',args)
assert before['console']=='series-s' and before['build']==old
ini=P(before['settings'])
ini_hash=sha(ini.read_bytes())
change={'LARP_TEX_BLOCK_MB':'32','LARP_COMPACT_TEXTURES':'pressure'}
for mapping in (profile,item['ambiente'],before['options']):
 assert mapping['LARP_TEX_BLOCK_MB']=='64' and mapping['LARP_COMPACT_TEXTURES']=='0'
 mapping.update(change)
before['build']=new
(here/'planned.json').write_bytes(dump(before))
sp.run(['pwsh','-NoProfile','-File',str(here/'verify.ps1'),str(here/'planned.json')],check=True)
if '--check' in sys.argv:print('Backup, caps, original files and cache verified');sys.exit()
assert 'Finished ' in (here/'release.log').read_text('utf-8-sig')
payload=exe.read_bytes()
assert ('sant-next-'+new).encode() in payload
meta['commit']=new
meta['files']['bin/vodka.exe']=sha(payload)
meta['files']['suporte/perfil.json']=sha(dump(profile))
item.update(commit=new,sha256=sha(payload).upper(),base='Sant-VI Next · sant/next-vram-s')
updates={'bin/vodka.exe':payload,'suporte/perfil.json':dump(profile),'suporte/build.json':dump(meta),'vereda/capacidades-builds.json':(json.dumps(matrix,ensure_ascii=False,separators=(',',':'))+'\n').encode(),'vereda/versoes.json':dump(catalog)}
idle()
touched=[]
try:
 for k,b in updates.items():
  assert targets[k].read_bytes()==orig[k]
  touched.append(k)
  save(targets[k],b)
 for cmd,arguments in [('jogar-versao.ps1',args),('jogar-sant-vi-next.ps1',direct)]:
  result=dry(cmd,arguments)
  assert result==before, [k for k in result if result[k]!=before.get(k)]
  (here/(cmd+'.json')).write_bytes(dump(result))
 assert ini_hash==sha(ini.read_bytes())
 for key,h in meta['files'].items(): assert sha((n/key).read_bytes())==h,key
 sp.run([sys.executable,'-B',str(here/'cache.py')],check=True)
 (here/'installed.json').write_bytes(dump({k:sha(b) for k,b in updates.items()}))
 print('Verified',new,sha(payload))
except BaseException:
 for k in reversed(touched):
  if targets[k].read_bytes()==updates[k]: save(targets[k],orig[k])
 raise