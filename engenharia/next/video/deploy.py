from pathlib import Path as P
import json, shutil, hashlib, tempfile, subprocess as sp, os, re, sys
here = P(__file__).resolve().parent
root=P('C:/Sant-VI-dev/Sant-VI-Next')
stage=P('C:/Sant-VI-dev/Next-build/cap-video')
bk=stage.parent/'backup-video-bafb5076'
l=P('C:/Users/joaop/Projetos/Lancador')
ini=l.parent/'Sant-VI/forks/sant-vi-next/data/7952987A/settings.ini'
old='bafb5076c14e0b80e7fe11c1689f869877a97956'
new='b25b87edaec84346f5cc3566d2e61390d630cae5'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def serialize(x):return (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,raw):
 assert p.parent.resolve()==p.parent and not p.is_symlink()
 with tempfile.NamedTemporaryFile('wb',dir=p.parent,delete=False) as tmp:tmp.write(raw)
 os.replace(tmp.name,p)
def check_pc():
 sp.run(['pwsh.exe','-NoProfile','-Command','if(Get-Process Vereda,vodka,game_scarlett_master,MiniXS,lancador -ErrorAction Ignore){exit 1}'],check=True)
assert __debug__
check_pc()
meta=read(bk/'suporte/build.json')
assert meta['commit']==old and sha(bk/'bin/vodka.exe')==meta['files']['bin/vodka.exe']
for k,h in meta['files'].items():
 assert sha(root/k)==h and (not k.startswith("bin/") or sha(bk/k)==h),k
assert (root/'partida/cache'/('preparado-'+meta['epoch'])).read_text().strip()==old
assert sha(root/'suporte/build.json')==sha(bk/'suporte/build.json')
for k in ['versoes.json','capacidades-builds.json','gerar-capacidades.py','jogar-versao.ps1','jogar-sant-vi-next.ps1','Vereda.exe']:
 assert sha(l/k)==sha(bk/'Vereda'/k),k
assert sha(ini)==sha(bk/'Vereda/settings.ini')
exe=stage.parent/'target/release/vodka.exe'
assert ('sant-next-'+new).encode() in exe.read_bytes()
catalog=read(l/'versoes.json')
item=next(v for v in catalog if v['id']=='sant-vi-next')
assert item['commit']==old and item['sha256'].lower()==meta['files']['bin/vodka.exe']
meta['shaderCacheCommit']=old
meta['commit']=new
meta['files']['bin/vodka.exe']=sha(exe)
extra=['bin/dlss/nvngx_latewarp.dll']+['bin/xess/'+k for k in ['libxess.dll','libxess_fg.dll','libxell.dll','LICENSE.txt']]
for k in extra:
 assert not (root/k).exists()
 meta['files'][k]=sha(stage/k)
item.update(commit=new,sha256=sha(exe).upper(),data='2026-12-14',base='Sant-VI Next · sant/next-video',descricao='Series X com DLSS, XeSS, DLSS-G até 4×, XeFG 2×, Ray Reconstruction e Reflex 2 experimental.')
for key in ('RESOLUTION','UPSCALER','UPSCALER_SCALE','FRAME_RATE','FRAME_GENERATION','FRAME_GENERATOR','XESS_FG','RR','REFLEX','FRAME_WARP'):
 item['ambiente'].pop('LARP_'+key,None)
item['ambiente']['LARP_XESS_PATH']=str(root/'bin/xess')
matrix=read(l/'capacidades-builds.json')
matrix['builds'][new]=read(here/'caps.json')
assert matrix['builds'][new]['fg_limits']=={'xess':2,'dlss':4}
current=matrix['installed']['sant-vi-next']
current.update(commit=new,boot={key:v for key,v in item['ambiente'].items() if '_FG_' in key or key.endswith(('_ANR_PATH','_DLSS_PATH','_FSR_PATH','_STREAMLINE_DIR','_RESOLUTION'))})
raw=ini.read_bytes()
newline=b'\r\n' if b'\r\n' in raw else b'\n'
more=[(k+' = '+v).encode() for k,v in [('frame_warp','off'),('ray_reconstruction','off'),('frame_rate','40')] if not re.search(r'(?im)^'+k+r'\s*=',raw.decode('utf-8-sig'))]
newini=raw.replace(b'[picture]'+newline,b'[picture]'+newline+newline.join(more)+newline,1) if more else raw
assert newini.count(b'first_person = off')==1 and b'frame_rate = 40' in newini
assert not (l/'video-next.ps1').exists()
pending={root/k:(stage/k).read_bytes() for k in extra}
pending.update({root/'bin/vodka.exe':exe.read_bytes(), root/'suporte/build.json':serialize(meta),ini:newini})
for k in ('video-next.ps1','jogar-sant-vi-next.ps1','jogar-versao.ps1','gerar-capacidades.py'):
 pending[l/k]=(here/'Vereda'/k).read_bytes()
pending[l/'capacidades-builds.json']=(json.dumps(matrix,ensure_ascii=False,separators=(',',':'))+'\n').encode()
pending[l/'versoes.json']=serialize(catalog)
assert all(a==b for a,b in zip(read(l/'versoes.json')[1:],catalog[1:]))
assert not (root/'bin/xess').exists()
check_pc()
(root/'bin/xess').mkdir()
for p,raw in pending.items():
 write(p,raw)
 assert p.read_bytes()==raw,p
print('Installed',new,sha(exe),len(meta['files']),len(catalog))
