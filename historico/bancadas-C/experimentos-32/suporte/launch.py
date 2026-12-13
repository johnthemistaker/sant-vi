"""Local manual session. The game only writes to the Sant-VI 3 profile."""
from pathlib import Path
from datetime import datetime
import ctypes,os,sys,shutil,json,re
import hashlib
here=Path(__file__).resolve().parent
pkg=here.parent/'Jogar'
for file,expected in [('manifesto.json','88f2283202f5f226919bee1bd6ad5473501836ecdae7b6ea4e24785fdacd6f35'),('suporte/watch.py','b3439dd1e9d94a613f6298d0dc04ab153cd08a456ad4be7b7e382c7299d73b82')]:
 if hashlib.sha256((pkg/file).read_bytes()).hexdigest()!=expected:
  raise RuntimeError('Pacote manual alterado: '+file)
sys.path.insert(0,str(pkg/'suporte'))
import watch as w
arm=sys.argv[1]
if arm not in ('01','02','03','04','05'):raise ValueError('perfil')
state=pkg.parent/'perfis'/arm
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
import subprocess as sp, threading, time
class Monitor:
 interval_ms=250
 def __init__(self,logs):
  self.logs=logs
  self.child=None
  self.pid=0
  self.failed=False
  self.script=here/'nv-sample.py'
  self.cmd=[sys.executable,'-I','-B','-X','utf8',str(self.script),str(logs)]
 def __enter__(self):
  with (self.logs/'gpu-errors.log').open('xb') as errors:
   self.child=sp.Popen(self.cmd+['sample'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=errors,creationflags=sp.CREATE_NO_WINDOW)
  try:
   ready=threading.Event()
   def ack():
    if self.child.stdout.readline().strip()==b'ready':ready.set()
   waiter=threading.Thread(target=ack,daemon=True)
   waiter.start()
   waiter.join(15)
   if not ready.is_set():raise RuntimeError('Falha ao ler GPU. Consulte '+str(self.logs/'gpu-errors.log'))
   return self
  except BaseException:
   self.close()
   raise
 def __call__(self,pid,logs,elapsed):
  if not self.failed:
   try:
    if self.child.poll() is not None:raise RuntimeError('Coletor encerrou')
    if not self.pid:
     self.child.stdin.write((str(pid)+'\n').encode())
     self.child.stdin.flush()
     self.pid=pid
   except Exception as exc:
    self.failed=True
    try:w.mark(logs,'telemetria interrompida '+str(exc))
    except OSError:pass
  return False
 def close(self):
  try:self.child.stdin.close()
  except OSError:pass
  try:self.child.wait(timeout=6)
  except sp.TimeoutExpired:
   self.child.kill()
   self.child.wait(timeout=3)
  self.child.stdout.close()
 def __exit__(self,*args):
  try:
   self.close()
   if (self.logs/'play.err').is_file():
    with (self.logs/'gpu-errors.log').open('ab') as errors:
     sp.run(self.cmd+['summary'],stdout=sp.DEVNULL,stderr=errors,timeout=30,creationflags=sp.CREATE_NO_WINDOW,check=True)
  except Exception as exc:
   print('Conferir gpu.csv:',exc,flush=True)


def probe(data):
 # Exercise the original collector and its block join with real readings
 # and synthetic Present timestamps. The title must never run on this path.
 import csv,tempfile
 with tempfile.TemporaryDirectory(dir=state/'temporarios') as scratch:
  path=Path(scratch)
  with Monitor(path) as m:
   m(os.getpid(),path,0)
   start=time.time_ns()//1000
   time.sleep(1.80)
   end=time.time_ns()//1000
   n=48
   dt,tail=divmod(end-start,n)
   values=[dt]*(n-1)+[dt+tail]
   (path/'play.err').write_text(f'INFO larp_gpu::host: title present intervals raw end_unix_us={end} samples_us={values}'+chr(10)+'INFO larp_gpu::host: 25.0 fps, synthetic 8000 draws/frame'+chr(10)+'INFO larp_gpu::cardzones: the time by what ran graphics queue 31.25 between lists 2.3 a submission not yet sent 1.75 behind a wait for the copy queue 0.15'+chr(10),encoding='utf8')
  stats=read(path/'gpu-fim.json')
  gpu=read(path/'gpu.json')
  blocks=list(csv.DictReader((path/'gpu-blocos.csv').read_text(encoding='utf8').splitlines()))
  check(not m.failed and not (path/'gpu-errors.log').stat().st_size and stats['samples']>=5 and stats['partial']==0 and gpu['period_ms']==250,'Coleta incompleta')
  check(len(blocks)==1 and int(blocks[0]['samples'])>=4 and blocks[0]['frames']=='48' and blocks[0]['draws_per_frame']=='8000' and blocks[0]['not_sent_ms']=='1.75' and blocks[0]['graphics_ms']=='31.25','Cruzamento de sensores')
  check(all(blocks[0].get('median_'+k) for k in ('gpu_pct','graphics_mhz','sm_busy_pct','sm_occupancy_pct','dram_bw_pct','fp32_pct','power_instant_w','vram_device_mib')),'GPM incompleto')
  data.update(probe=stats,gpu=gpu,synthetic_block=blocks[0])
 w.guard()
 print(json.dumps(data,ensure_ascii=True))
 return 0

def main():
 profile=sys.argv[1]
 dry=sys.argv[2:]==['--dry-run']
 check(profile==arm and (len(sys.argv)==2 or dry),'perfil')
 check(not ctypes.windll.shell32.IsUserAnAdmin(),'Executar sem elevacao')
 w.guard()
 safe(pkg);safe(state);safe(here);safe(state/'temporarios')
 check(pkg.drive.upper()=='C:' and state.drive.upper()=='C:', 'Pacote fora do SSD C')
 manifest=read(pkg/'manifesto.json')
 check(manifest['revisao']=='0175fa27aa00da84991a54cf769c4db64be707a0','Build divergente')
 check(w.sha(here/'nv-sample.py')=='b8ae51ad70855cc040bb70eabae7630f8e6b9ba5d334a5206212e27543969348','Coletor divergente')
 check(set(manifest['arquivos'])=={p.relative_to(pkg).as_posix() for p in files(pkg) if p!=pkg/'manifesto.json'},'Arquivos inesperados ou ausentes')
 for n,h in manifest['arquivos'].items():check(w.sha(pkg/n)==h,n)
 title=Path(manifest['jogo']['file'])
 safe(title.parent)
 check(title.drive.upper()=='C:' and title.resolve()==title and w.sha(title)==manifest['jogo']['sha256'].lower(),'Jogo divergente')
 for sub in ('cache','data'):
  check(sum(1 for p in files(state/sub))>0,sub)
 raw=(state/'data/7952987A/settings.ini').read_text(encoding='utf-8-sig')
 for k,v in [('texture_detail','full'),('lighting_quality','high'),('reflection_quality','medium')]:
  check(any(line.strip().replace(' ','').lower()==k+'='+v for line in raw.splitlines()),k)
 check(any((state/'data/7952987A/saves').rglob('manifest')),'Save privado ausente')
 free=shutil.disk_usage(state).free
 check(free>3*2**30,'Pouco espaco em C')
 exe=pkg/'bin/vodka.exe'
 folder=state/'sessoes'/(datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-gpu-'+profile)
 logs=folder/'logs';temp=folder/'temp'
 env={k:v for k,v in os.environ.items() if not k.upper().startswith(('LARP_','DARNER_','CLANCY_','VKD3D_','SANT_','F3_'))}
 opts=manifest['perfis'][profile].copy()
 adapter=env.pop('S3_OPT_ADAPTER','').strip()
 check(adapter,'GPU ou driver ausente')
 campaign=dict(schema='s3-opt-v1',gpu=adapter,exe=manifest['arquivos']['bin/vodka.exe'],title=manifest['jogo']['sha256'],plan=manifest['arquivos']['resident.s3'],profile=profile,settings=opts)
 epoch=hashlib.sha256(json.dumps(campaign,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 journal=state/'cache/pipelines'/('s3-cost-'+epoch+'.txt')
 if adapter==manifest['historico']['adapter']:
  check(epoch==manifest['historico']['target_epochs'][profile],'Identidade PSO divergente')
 if journal.is_file():
  head=journal.read_bytes().split(b'\n',1)[0].split()
  check(len(head)==3 and head[:2]==[b'S3C1',epoch.encode()],'Cabecalho do historico divergente')
 opts['LARP_S3_COST_EPOCH']=epoch
 opts.update(LARP_S3_PLAN=str(pkg/'resident.s3'),LARP_DATA_DIR=str(state/'data'),LARP_CACHE_DIR=str(state/'cache'),
    LARP_GAME_DIR=str(title.parent),LARP_DLSS_PATH=str(pkg/'bin/dlss'),LARP_STREAMLINE_DIR=str(pkg/'bin/streamline'),
    LARP_SHADER_REPLACE=str(pkg/'bin/shader-replace'),TEMP=str(temp),TMP=str(temp))
 argv=['run',str(title),'--execute','--console','series-x','--stream-budget','2800']
 check('LARP_TIMELINE_PATH' not in opts and 'LARP_TIMELINE_V2' not in opts,'Timeline inesperada')
 for k,v in dict(LARP_FRAME_RATE='40',LARP_FRAME_GENERATION='off',LARP_XESS_FG='0',LARP_RR='off',LARP_DLSS_PRESET='K',LARP_UPSCALER='dlss',LARP_RESOLUTION='1920x1080',LARP_S31_REFILL='1',LARP_S31_WATCH_BATCH=str(int(arm=='05')),LARP_S32_UMAD=str(int(arm in ('02','04','05'))),LARP_S32_ISSUE=str(int(arm in ('03','04','05'))),LARP_S3_COPY_ORDER='1',LARP_S3_WATCH_SWEEP='1',LARP_RT_INDEXED='1',LARP_S32_FRONTIER='640',LARP_S32_PIN_CACHE='1',LARP_S32_EMPTY_BLOCK='0',LARP_S31_FIT='0',LARP_S31_COPY_ISLANDS='0',LARP_NVPROFILE_READONLY='1',LARP_CARD_TIMES='1',LARP_TITLE_PRESENT_RAW='1').items():check(opts[k]==v,k)
 data=dict(profile=profile,variant='mesh-0175fa2-'+profile,telemetry_ms=250,adapter=adapter,exe=str(exe),sha256=w.sha(exe),args=argv,env=opts,free=free,watchdog_s=14400,journal_found=journal.is_file(),journal_rows=len(journal.read_bytes().splitlines())-1 if journal.is_file() else 0)
 if dry:return probe(data)
 lock=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig')
 check('pid='+str(os.getppid()) in lock.splitlines(),'fila privada')
 safe(state/'sessoes')
 folder.mkdir();logs.mkdir();temp.mkdir()
 safe(logs);safe(temp)
 (logs/'config.json').write_text(json.dumps(data,indent=2),encoding='utf8')
 w.mark(logs,'mesh 0175fa2 GPU '+profile)
 with Monitor(logs) as mon:
  result=w.run(exe,argv,folder,env|opts,logs,14400,observer=mon,stall=240)
 w.guard()
 return result
if __name__=='__main__':sys.exit(main())
