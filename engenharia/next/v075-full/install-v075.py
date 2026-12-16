from pathlib import Path
import copy, hashlib, json, os, shutil, subprocess, sys, tempfile
work=Path('S:/Sant-VI-dev/engenharia/next/v075-full'); src=work.parent/'src'; backup=work/'backup-f72e1d67'; root=Path('C:/Sant-VI-dev/Sant-VI-Next'); launcher=Path('C:/Users/joaop/Projetos/Lancador'); built=Path('C:/Sant-VI-dev/Next-build/target/release/SantVi.exe')
sys.path.insert(0,str(src/'scripts/next')); sys.dont_write_bytecode=True
from package import validate_shaders

def sha(p):
 with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def dump(x): return (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def idle():
 subprocess.run(['pwsh','-NoProfile','-Command','if (Get-Process vodka,SantVi,game_scarlett_master -ErrorAction Ignore) {exit 1}'],check=True)
def atomic(p,b):
 with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
  n=f.name; f.write(b); f.flush(); os.fsync(f.fileno())
 os.replace(n,p)
def dry(args):
 p=subprocess.run(['pwsh','-NoProfile','-File',*args],cwd=launcher,capture_output=True,text=True,encoding='utf-8-sig'); assert p.returncode==0,(args,p.stdout,p.stderr); obj=json.loads(p.stdout[p.stdout.index('{'):]); return obj

idle(); head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip(); assert not subprocess.check_output(['git','status','--porcelain'],cwd=src,text=True).strip(); marker=('VODKA-BUILD-ID:sant-next-'+head+';').encode(); assert marker in built.read_bytes()
index={}
for line in (backup/'index.sha256').read_text(encoding='utf-8').splitlines():
 h,n=line.split(' *./',1); assert sha(backup/n)==h; index[n]=h
settings=Path('C:/Users/joaop/Projetos/Sant-VI/forks/sant-vi-next/data/7952987A/settings.ini'); assert sha(settings)==index['settings.ini']
oldfiles={root/'bin/SantVi.exe':'bin/SantVi.exe',root/'suporte/perfil.json':'suporte/perfil.json',root/'suporte/build.json':'suporte/build.json',launcher/'versoes.json':'launcher/versoes.json',launcher/'capacidades-builds.json':'launcher/capacidades-builds.json',root/'Configurar Shader Heap NVIDIA (Admin).cmd':'Configurar Shader Heap NVIDIA (Admin).cmd'}
for p,n in oldfiles.items(): assert sha(p)==index[n],str(p)
shader=root/'bin/shader-replace'; before={p.relative_to(shader).as_posix():sha(p) for p in shader.rglob('*') if p.is_file()}; expected={k.removeprefix('bin/shader-replace/'):v for k,v in index.items() if k.startswith('bin/shader-replace/')}; assert before==expected
sources,outputs=validate_shaders(src/'target/shader-replace',fresh=True); assert len(outputs)==196 and sum(p.suffix=='.dxil' for p in outputs)==110
stage=root/'bin/shader-replace-v075-stage'; previous=root/'bin/shader-replace-v075-previous'; assert not stage.exists() and not previous.exists(); stage.mkdir()
for n in outputs:
 p=stage/n; p.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src/'target/shader-replace'/n,p)
assert len([p for p in stage.rglob('*') if p.is_file()])==196
for n in outputs: assert sha(stage/n)==sha(src/'target/shader-replace'/n)
profile=(src/'scripts/next/perfil.json').read_bytes(); opts=json.loads(profile); meta=read(root/'suporte/build.json'); assert meta['commit'].startswith('f72e1d67'); meta['files']={k:v for k,v in meta['files'].items() if not k.startswith('bin/shader-replace/')}; meta['files'].update({'bin/shader-replace/'+n.as_posix():sha(stage/n) for n in outputs}); meta['files']['bin/SantVi.exe']=sha(built); meta['files']['suporte/perfil.json']=hashlib.sha256(profile).hexdigest(); meta['commit']=head; meta['shaderCacheCommit']=head; meta['epoch']=hashlib.sha256(json.dumps(meta['files'],sort_keys=True).encode()).hexdigest()
rows=read(launcher/'versoes.json'); entry,=[x for x in rows if x['id']=='sant-vi-next']; assert entry['commit'].startswith('f72e1d67'); entry.update(commit=head,sha256=sha(built).upper(),base='Sant-VI Next · VODKA v0.7.5 + Clancy v1.9.1 + HUD-less/Reflex 2',data='2026-12-15'); removed={'RESOLUTION','UPSCALER','UPSCALER_SCALE','FRAME_RATE','FRAME_GENERATION','FRAME_GENERATOR','XESS_FG','RR','REFLEX','FRAME_WARP','FRAME_WARP_WITH_FG','NEXT_INI'}; env={k:v for k,v in opts.items() if not (k.startswith('LARP_') and k[5:] in removed)}; oldenv=entry['ambiente']; env.update({k:oldenv[k] for k in ['LARP_XESS_PATH','LARP_GAME_DIR','LARP_DATA_DIR','LARP_SHADER_REPLACE','LARP_DLSS_PATH','LARP_STREAMLINE_DIR','LARP_S3_PLAN']}); env['LARP_S3_COST_EPOCH']=meta['epoch']; entry['ambiente']=env
caps=read(launcher/'capacidades-builds.json'); old=caps['installed']['sant-vi-next']['commit']; assert old.startswith('f72e1d67'); new=copy.deepcopy(caps['builds'][old]); fields=new['fields']; definitions={'frame_warp_reach':(['1.0','1.5','1.9','2.5','3.0','4.0'],'LARP_FRAME_WARP_MAX_DEG'),'rain_fix':(['off','on'],None),'neural_rendering':(['off','on'],None),'neural_rendering_scale':(['100%','75%','50%','25%'],None),'first_person':(['off','on'],'LARP_FIRST_PERSON'),'first_person_fov':([str(x) for x in range(70,121)],None),'depth_of_field':(['off','on'],'LARP_DEPTH_OF_FIELD')}
for k,(v,e) in definitions.items(): fields[k]={'key':k,'values':v,'env':e}
for name in new.get('sources',{}):
 p=src/name
 if p.is_file(): new['sources'][name]=sha(p)
caps['builds'][head]=new; caps['installed']['sant-vi-next']['commit']=head
updates={root/'bin/SantVi.exe':built.read_bytes(),root/'suporte/perfil.json':profile,root/'suporte/build.json':dump(meta),launcher/'capacidades-builds.json':dump(caps),launcher/'versoes.json':dump(rows)}; originals={p:p.read_bytes() for p in updates}; touched=[]; swapped=False
try:
 idle()
 for p,n in oldfiles.items(): assert sha(p)==index[n],str(p)
 os.replace(shader,previous)
 try: os.replace(stage,shader); swapped=True
 except BaseException: os.replace(previous,shader); raise
 for p,b in updates.items():
  idle(); assert p.read_bytes()==originals[p],str(p); atomic(p,b); touched.append(p); assert p.read_bytes()==b
 for n,h in meta['files'].items():
  if n!='bin/bindings.ini': assert sha(root/n)==h,n
 plans={}
 for name,cmd in [('launcher',['jogar-versao.ps1','-Versao','sant-vi-next','-Seco']),('direct',['jogar-sant-vi-next.ps1','-Config',str(root/'suporte/build.json'),'-Modo','seco'])]:
  plans[name]=dry(cmd); assert plans[name]['build']==head; (work/(name+'-dry.json')).write_bytes(dump(plans[name]))
 bad=subprocess.run([str(root/'bin/SantVi.exe'),'nvprofile','--mb','512'],capture_output=True,text=True,errors='replace'); assert bad.returncode==1 and 'use 1024 ou 2048' in (bad.stdout+bad.stderr),(bad.returncode,bad.stdout,bad.stderr); (work/'nvprofile-invalid.txt').write_text(bad.stdout+bad.stderr,encoding='utf-8'); assert sha(settings)==index['settings.ini']
 receipt={'commit':head,'previous':old,'sha256':sha(built),'shader_files':196,'dxil':110,'sidecars':86,'epoch':meta['epoch'],'dry_runs':{k:'ok' for k in plans},'nvprofile_read_only':'unavailable: command can write driver profile','nvprofile_512_exit':bad.returncode,'settings_sha256':index['settings.ini'],'backup':str(backup)}; (work/'installed.json').write_bytes(dump(receipt)); (work/'INSTALACAO.md').write_text('# Instalação Sant-VI Next\n\n```json\n'+json.dumps(receipt,ensure_ascii=False,indent=2)+'\n```\n\nVerificação offline; jogo não iniciado. Caches existentes preservados.\n',encoding='utf-8'); print(json.dumps(receipt,ensure_ascii=False))
except BaseException:
 idle()
 for p in reversed(touched):
  if p.read_bytes()==updates[p]: atomic(p,originals[p])
  else: print('ROLLBACK CONFLICT',p,file=sys.stderr)
 if swapped:
  os.replace(shader,stage); os.replace(previous,shader)
 raise
