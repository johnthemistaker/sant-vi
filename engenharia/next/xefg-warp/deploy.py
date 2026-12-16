from pathlib import Path as P
import json,os,re,tempfile,subprocess as sp,hashlib,sys
here=P(__file__).resolve().parent
base=P('C:/Sant-VI-dev')
dest=base/'Sant-VI-Next'
bk=base/'Next-build/backup-xefg-warp-b25b87ed'
l=P('C:/Users/joaop/Projetos/Lancador')
ini=l.parent/'Sant-VI/forks/sant-vi-next/data/7952987A/settings.ini'
exe=base/'Next-build/target/release/vodka.exe'
next_exe=l/'app/target/release/lancador.exe'
old='b25b87edaec84346f5cc3566d2e61390d630cae5'
new='47863b3350f286f562f26d5939e26cf5e8749d3d'
def sha(f):
 with f.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def read(f):return json.loads(f.read_text('utf-8-sig'))
def dump(o):return (json.dumps(o,ensure_ascii=False,indent=2)+'\n').encode()
def guard():
 sp.run(['pwsh.exe','-NoProfile','-Command','if(Get-Process Vereda,lancador,vodka,larp,game_scarlett_master,MiniXS -ErrorAction Ignore){exit 1}'],check=True)
def replace(f,buf):
 assert f.resolve(strict=True)==f and f.stat().st_nlink==1
 with tempfile.NamedTemporaryFile('wb',delete=False,dir=f.parent) as w:w.write(buf)
 os.replace(w.name,f)
 assert f.read_bytes()==buf
assert __debug__
guard()
for row in (bk/'SHA256SUMS.txt').read_text('utf-8-sig').splitlines():
 h,rel=row.split(' ',1);assert sha(bk/rel)==h.lower()
meta=read(bk/'suporte/build.json')
assert meta['commit']==old and meta['shaderCacheCommit'].startswith('bafb5076')
for k,h in meta['files'].items():assert sha(dest/k)==h,k
assert sha(dest/'suporte/build.json')==sha(bk/'suporte/build.json')
for k in ('Vereda.exe','versoes.json','capacidades-builds.json','gerar-capacidades.py','video-next.ps1','jogar-sant-vi-next.ps1'):
 assert sha(l/k)==sha(bk/'Vereda'/k),k
assert sha(ini)==sha(bk/'Vereda/settings.ini')
catalog=read(l/'versoes.json')
item=next(v for v in catalog if v['id']=='sant-vi-next')
assert item['commit']==old
assert item['sha256'].lower()==meta['files']['bin/vodka.exe']
mat=read(l/'capacidades-builds.json')
cap=read(here/'caps.json')
assert cap['fg_limits']=={'xess':2,'dlss':4} and 'frame_warp_xefg' in cap['backends']
assert cap['fields']==mat['builds'][old]['fields']
mat['builds'][new]=cap
mat['installed']['sant-vi-next']['commit']=new
raw=ini.read_bytes()
for k,v in dict(upscaler='dlss',frame_generator='xess',frame_generation='2x',reflex='boost',frame_warp='on',ray_reconstruction='on').items():
 raw,n=re.subn(rb'(?m)^('+k.encode()+rb'[ \t]*=[ \t]*)[^\r\n]*',lambda m:m[1]+v.encode(),raw)
 assert n==1,k
if '--check' in sys.argv:
 print('Backup verified; metadata and INI prepared');sys.exit()
assert ('sant-next-'+new).encode() in exe.read_bytes()
assert 'Finished' in (here/'release2.log').read_text('utf-8-sig')
assert 'Matched 88963 entries' in (here/'proof.log').read_text('utf-8-sig')
assert sha(next_exe)!=sha(l/'Vereda.exe')
meta.update(commit=new)
meta['files']['bin/vodka.exe']=sha(exe)
item.update(commit=new,sha256=sha(exe).upper(),descricao='DLSS, XeSS, DLSS-G até 4× ou XeFG 2×. Frame Warp experimental com DLSS e Ray Reconstruction opcional.')
updates={dest/'bin/vodka.exe':exe.read_bytes(),dest/'suporte/build.json':dump(meta),l/'capacidades-builds.json':(json.dumps(mat,ensure_ascii=False,separators=(',',':'))+'\n').encode(),l/'versoes.json':dump(catalog),ini:raw}
for k in ('video-next.ps1','gerar-capacidades.py'):updates[l/k]=(here/'vereda'/k).read_bytes()
updates[l/'Vereda.exe']=next_exe.read_bytes()
guard()
orig={p:p.read_bytes() for p in updates}
try:
 for p,v in updates.items():replace(p,v)
 for cmd in [['jogar-versao.ps1','-Versao','sant-vi-next'],['jogar-sant-vi-next.ps1','-Config',str(dest/'suporte/build.json')]]:
  b=sp.check_output(['pwsh.exe','-NoProfile','-File',*cmd,'-Seco'],cwd=l).decode('utf8')
  result=json.loads(b[b.index('{'):])
  assert result['build']==new and result['cacheShadersPreparado'] and result['manifestoAnteriorEncontrado']
  for k,v in dict(UPSCALER='dlss',FRAME_GENERATOR='xess',XESS_FG='2',FRAME_GENERATION='2x',REFLEX='boost',FRAME_WARP='on',FRAME_WARP_WITH_FG='1',RR='on',NVPROFILE_READONLY='1').items():assert result['options']['LARP_'+k]==v,k
  (here/(cmd[0]+'.json')).write_bytes(dump(result))
 print('OK',sha(dest/'bin/vodka.exe'),sha(l/'Vereda.exe'))
except BaseException:
 for p in reversed(list(orig)):
  if p.read_bytes()!=orig[p]:replace(p,orig[p])
 raise

