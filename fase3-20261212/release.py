from session import *
from verify_seed import seed_ok
from trial import inputs
import subprocess,zipfile
import argparse
processcheck()
parser=argparse.ArgumentParser()
parser.add_argument('rev')
parser.add_argument('winner')
parser.add_argument('seed')
o=parser.parse_args()
ref=ssd/'builds'/(o.rev+'-route')
check(all(re.fullmatch('[a-z0-9_-]+',v) for v in vars(o).values()),'names')
winner=ssd/'sessoes'/o.winner
seed=ssd/'sessoes'/o.seed
seed_ok(winner);seed_ok(seed)
check(o.rev=='ee54fe9' and o.seed=='s3-rua2' and re.fullmatch(r's3-replay[0-9]{2}',o.winner),'source')
validation=read(winner/'logs/route-result.json')
check(validation['ok'] and len(validation['points'])==5,'incomplete path')
check(read(winner/'inicio.json')==read(ssd/'sessoes/s3-confirm40/inicio.json'),'initial image')
check(shutil.disk_usage(ssd).free>7.5*2**30,'insufficient room to stage')
check(all(sha(seed/k)==row[1] for k,row in read(winner/'inicio.json').items() if k.startswith('cache/')),'changed seed')
cfg=read(winner/'logs/config.json')
check(Path(cfg['env']['LARP_S3_PLAN'])==ref/'resident.s3','plan used')
check(sha(ref/'resident.s3')==read(lab/'evidence/plan-route.json')['sha256'],'plan hash')
check(read(seed/'logs/config.json')['sha256']==cfg['sha256'],'seed revision')
check(cfg['args']==['run',str(title()),'--execute','--console','series-x','--stream-budget','2800'],'launch args')
check(cfg['sha256']==sha(ref/'bin/vodka.exe')==sha(lab/'bin'/o.rev/'vodka.exe'),'release')
tag=subprocess.check_output(['git','-C','src','rev-parse','HEAD']).decode().strip()
check(tag.startswith(o.rev) and not subprocess.check_output(['git','-C','src','status','--porcelain']),'git')
dest=ssd/'Jogar';state=ssd/'partida';tools=dest/'suporte'
for d in [dest,state,tools,state/'sessoes']:
 if d.exists():chain(d)
 else:mkdir(d)
check(not list(tree(state)) and not any((state/'sessoes').iterdir()),'state in use')
check(not (dest/'manifesto.json').exists() and not list(dest.glob('*.cmd')),'already sealed')
expected=set(read(ref/'files.json'))|{'suporte/'+k for k in ['drs.json','watch.py','launch.py','start.ps1','fila-pesada.ps1','LICENSE']}
check(all(f.relative_to(dest).as_posix() in expected for f in tree(dest)),'staging')
def stage(a,b):
 if b.exists():
  chain(a);chain(b);check(b.stat().st_nlink==1 and not a.samefile(b) and sha(a)==sha(b),b)
  return sha(b)
 return copy(a,b)
for n,h in read(ref/'files.json').items():check(stage(ref/n,dest/n)==h,n)
for n in ['drs.json','watch.py','launch.py','start.ps1']:stage(lab/n,tools/n)
queue=Path('C:/Users/joaop/Projetos/Sant-VI/ReC-relatorios/_work/sant-vi-ng-c1-20261205/fila-pesada.ps1')
check(sha(queue)=='1c380ae6988edf3fa88519ce9c5851fb5eca18d1fb0c95b088fac325b2fca7fd','queue')
stage(queue,tools/'fila-pesada.ps1')
stage(lab/'src/LICENSE',tools/'LICENSE')
opts={k:v for k,v in cfg['env'].items() if k not in ('TEMP','TMP','LARP_TIMELINE_V2','LARP_TIMELINE_PATH','LARP_S3_PLAN','LARP_CACHE_DIR','LARP_DATA_DIR','LARP_GAME_DIR','LARP_SHADER_REPLACE','LARP_STREAMLINE_DIR','LARP_DLSS_PATH')}
check(not any(':' in str(v) for v in opts.values()),'unexpected path')
profiles={}
for i,label in [('01','Fase 3 - 30 FPS - DLSS Quality K - FG off'),('02','Fase 3 - 40 FPS - DLSS Quality K - FG off'),('03','Fase 3 - Diagnostico - Timeline V2')]:
 profiles[i]=opts|{'LARP_FRAME_RATE':('40' if i=='02' else '30')}
 cmd=f'''@echo off
setlocal
set "dry="
if /i "%~1"=="--dry-run" set "dry=-DryRun"
if not "%~1"=="" if not defined dry exit /b 2
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0suporte\\start.ps1" -ProfileId {i} %dry%
set "code=%errorlevel%"
if not "%code%"=="0" if not defined dry (
 echo Sessao encerrada com codigo %code%. Consulte ..\\partida\\fila e ..\\partida\\sessoes.
 pause
)
exit /b %code%
'''
 (dest/f'{i} - {label}.cmd').write_bytes(cmd.replace('\n','\r\n').encode('ascii'))
game=read(f25/'AB/candidata/manifest.json')['title']
title()
files={p.relative_to(dest).as_posix():sha(p) for p in tree(dest)}
put(dest/'manifesto.json',dict(revisao=tag,base='a3afc7a9efc494d1eb05b530003071f0ca55211d',perfil=o.winner,semente=o.seed,jogo={'file':game['file'],'sha256':game['sha256']},perfis=profiles,arquivos=files))
files['manifesto.json']=sha(dest/'manifesto.json')
put(lab/'evidence'/'sha256-release.json',files)
print('sha verified',len(files),files['bin/vodka.exe'],flush=True)
print('state',inputs(seed,state),flush=True)
for cmd in sorted(dest.glob('*.cmd')):
 out=subprocess.run([str(cmd),'--dry-run'],capture_output=True,cwd=dest,timeout=120)
 if out.returncode:
  print(out.stderr.decode('utf8','replace'));print(out.stdout.decode('utf8','replace'));raise SystemExit(1)
 d=json.loads(out.stdout)
 check(d['profile']==cmd.name[:2] and d['sha256']==files['bin/vodka.exe'],cmd)
 put(lab/'evidence'/('dry-'+cmd.name[:2]+'.json'),d)
 print(cmd, d['env']['LARP_FRAME_RATE'],'OK')
check(files=={p.relative_to(dest).as_posix():sha(p) for p in tree(dest)},'sealed')
guard()
