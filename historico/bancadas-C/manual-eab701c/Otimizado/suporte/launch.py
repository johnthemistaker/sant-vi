"""Local manual session. The game only writes to the Sant-VI 3 profile."""
from pathlib import Path
from datetime import datetime
import ctypes,os,sys,shutil,json,re
import hashlib
here=Path(__file__).resolve().parent
pkg=here.parent.parent/'Jogar'
for file,expected in [('manifesto.json','9c799972979f36ca31a255835357028250de49d176021bece117ee3390e153c4'),('suporte/watch.py','39636774dc8949d71a5d730859492fab196a0c90e79b4af4816c2d9ce3f33290')]:
 if hashlib.sha256((pkg/file).read_bytes()).hexdigest()!=expected:
  raise RuntimeError('Pacote manual alterado: '+file)
sys.path.insert(0,str(pkg/'suporte'))
import watch as w
state=pkg.parent/'partida'
def check(ok,msg):
 if not ok:raise RuntimeError(str(msg))
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def plain(p):
 st=p.lstat()
 check(not st.st_file_attributes&1024 and st.st_nlink==1,p)
def safe(p):
 for q in [*reversed(p.parents),p]:plain(q)
def files(d):
 safe(d)
 for root,dirs,names in os.walk(d,onerror=lambda e:(_ for _ in ()).throw(e)):
  for sub in dirs:plain(Path(root)/sub)
  for name in names:
   p=Path(root)/name
   plain(p)
   yield p
def main():
 profile=sys.argv[1]
 dry=sys.argv[2:]==['--dry-run']
 check(profile in ('01','02','03') and (len(sys.argv)==2 or dry),'perfil')
 check(not ctypes.windll.shell32.IsUserAnAdmin(),'Executar sem elevacao')
 w.guard()
 safe(pkg);safe(state)
 check(pkg.drive.upper()=='C:' and state.drive.upper()=='C:', 'Pacote fora do SSD C:')
 manifest=read(pkg/'manifesto.json')
 check(manifest['revisao']=='eab701c519f6dc429ec7e5ef2e75bb7615fa4dd9','Versao P0 divergente')
 check(manifest['arquivos']['bin/vodka.exe']=='08e9c577b8d7e81d6f7060c75a0631083f5e5904b04c45c33b5722863f75dda1','EXE P0 divergente')
 check(manifest['arquivos']['resident.s3']=='453470afe322002ccd965cedf6b7790facfa58688ada591c1076ec6814b78e42','Plano P0 divergente')
 check(set(manifest['arquivos'])=={p.relative_to(pkg).as_posix() for p in files(pkg) if p!=pkg/'manifesto.json'},'Arquivos inesperados ou ausentes')
 for n,h in manifest['arquivos'].items():check(w.sha(pkg/n)==h,n)
 title=Path(manifest['jogo']['file'])
 safe(title.parent)
 check(title.drive.upper()=='C:' and title.resolve()==title,'Jogo fora de C:')
 check(w.sha(title)==manifest['jogo']['sha256'].lower(),title)
 for folder in ('cache','data'):
  check(sum(1 for f in files(state/folder))>0,folder)
 raw=(state/'data/7952987A/settings.ini').read_text(encoding='utf-8-sig')
 for k,v in [('texture_detail','full'),('lighting_quality','high'),('reflection_quality','medium')]:
  check(re.search(r'(?im)^'+k+r'\s*=\s*'+v+r'\s*$',raw),k)
 check(any((state/'data/7952987A/saves').rglob('manifest')),'save privado')
 free=shutil.disk_usage(state).free
 check(free>(5 if profile=='03' else 3)*2**30,'Pouco espaco em C:')
 free_c=shutil.disk_usage('C:/').free
 check(free_c>3*2**30,'Pouco espaco no disco do sistema C:')
 exe=pkg/'bin/vodka.exe'
 folder=state/'sessoes'/(datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-opt-'+profile)
 logs=folder/'logs';temp=folder/'temp'
 env={k:v for k,v in os.environ.items() if not k.upper().startswith(('LARP_','DARNER_','CLANCY_','VKD3D_','SANT_','F3_'))}
 opts=manifest['perfis'][profile].copy()
 check(all(opts.get(k)=='0' for k in ('LARP_S3_BIND_RUNS','LARP_S3_FEED_INDEX','LARP_S3_COPY_ORDER','LARP_S3_WATCH_SWEEP','LARP_S3_FAMILIES')) and 'LARP_S3_COST_EPOCH' not in opts,'Perfil P0 divergente')
 adapter=env.pop('S3_OPT_ADAPTER','').strip()
 check(adapter,'GPU ou driver ausente')
 opts.update(LARP_S3_COPY_ORDER='1',LARP_S3_WATCH_SWEEP='1')
 # Keep a stable learning history per build, driver, plan and mode.
 campaign=dict(schema='s3-opt-v1',gpu=adapter,exe=manifest['arquivos']['bin/vodka.exe'],
    title=manifest['jogo']['sha256'],plan=manifest['arquivos']['resident.s3'],profile=profile,settings=opts)
 opts['LARP_S3_COST_EPOCH']=hashlib.sha256(json.dumps(campaign,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 opts.update(LARP_S3_PLAN=str(pkg/'resident.s3'),LARP_DATA_DIR=str(state/'data'),LARP_CACHE_DIR=str(state/'cache'),
    LARP_GAME_DIR=str(title.parent),LARP_DLSS_PATH=str(pkg/'bin/dlss'),LARP_STREAMLINE_DIR=str(pkg/'bin/streamline'),
    LARP_SHADER_REPLACE=str(pkg/'bin/shader-replace'),TEMP=str(temp),TMP=str(temp))
 if profile=='03':opts.update(LARP_TIMELINE_PATH=str(logs/'timeline.tsv'),LARP_TIMELINE_V2='1')
 argv=['run',str(title),'--execute','--console','series-x','--stream-budget','2800']
 for k,v in {'LARP_FRAME_RATE':'40' if profile=='02' else '30','LARP_FRAME_GENERATION':'off','LARP_XESS_FG':'0','LARP_RR':'off','LARP_DLSS_PRESET':'K','LARP_UPSCALER':'dlss','LARP_RESOLUTION':'1920x1080','LARP_WAIT_PIPELINES':'1','LARP_QUAD_VARIANT_WAIT':'1','LARP_NVPROFILE_READONLY':'1'}.items():
  check(opts[k]==v,k)
 for k,v in {'LARP_UPSCALER_SCALE':'0.6666666666666666','LARP_ALIAS_TILED':'1','LARP_TEX_BLOCK_MB':'64','LARP_HEAP_DIRECT':'0','LARP_OBJECT_DIRECT':'0','LARP_GPU_DETILE':'0','LARP_COMPACT_TEXTURES':'0','LARP_S3_COMPUTE':'1','LARP_RT_INDEXED':'1','LARP_TABLE_PAGES':'staged','LARP_EVENT_CAP':'1'}.items():
  check(opts[k]==v,k)
 check(('LARP_TIMELINE_PATH'in opts)==(profile=='03'),'trace')
 data=dict(profile=profile,variant="otimizado",adapter=adapter,exe=str(exe),sha256=w.sha(exe),args=argv,env=opts,free=free,free_c=free_c,watchdog_s=14400)
 if dry:
  print(json.dumps(data,ensure_ascii=True));return 0
 lock=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig')
 check('pid='+str(os.getppid()) in lock.splitlines(),'fila privada')
 safe(state/'sessoes')
 folder.mkdir();logs.mkdir();temp.mkdir()
 safe(logs);safe(temp)
 (logs/'config.json').write_text(json.dumps(data,indent=2),encoding='utf8')
 w.mark(logs,'manual otimizado '+profile)
 result=w.run(exe,argv,folder,env|opts,logs,14400,stall=240)
 w.guard()
 return result
if __name__=='__main__':sys.exit(main())
