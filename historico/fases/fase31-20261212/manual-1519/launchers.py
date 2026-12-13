from install import *
pkg=dest/'Jogar'
support=dest/'suporte'
manifest=read(pkg/'manifesto.json')
oldsrc=(old/'Otimizado/suporte/launch-gpu.py').read_text(encoding='utf-8-sig')
src=oldsrc.split('def main():')[0].replace('here.parent.parent/','here.parent/').replace(sha(old/'Jogar/manifesto.json'),sha(pkg/'manifesto.json')).replace(sha(old/'Jogar/suporte/watch.py'),sha(pkg/'suporte/watch.py'))
src+='''
def probe(data):
 # Exercise the original collector and its block join with real readings
 # and synthetic Present timestamps. The title must never run on this path.
 import csv,tempfile
 with tempfile.TemporaryDirectory(dir=state.parent/'temporarios') as scratch:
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
 check(profile in ('B','CPU') and (len(sys.argv)==2 or dry),'perfil')
 check(not ctypes.windll.shell32.IsUserAnAdmin(),'Executar sem elevacao')
 w.guard()
 safe(pkg);safe(state);safe(here);safe(state.parent/'temporarios')
 check(pkg.drive.upper()=='C:' and state.drive.upper()=='C:', 'Pacote fora do SSD C')
 manifest=read(pkg/'manifesto.json')
 check(manifest['revisao']=='REV_ID','Build divergente')
 check(w.sha(here/'nv-sample.py')=='SAMPLER_ID','Coletor divergente')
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
  head=journal.read_bytes().split(b'\\n',1)[0].split()
  check(len(head)==3 and head[:2]==[b'S3C1',epoch.encode()],'Cabecalho do historico divergente')
 opts['LARP_S3_COST_EPOCH']=epoch
 opts.update(LARP_S3_PLAN=str(pkg/'resident.s3'),LARP_DATA_DIR=str(state/'data'),LARP_CACHE_DIR=str(state/'cache'),
    LARP_GAME_DIR=str(title.parent),LARP_DLSS_PATH=str(pkg/'bin/dlss'),LARP_STREAMLINE_DIR=str(pkg/'bin/streamline'),
    LARP_SHADER_REPLACE=str(pkg/'bin/shader-replace'),TEMP=str(temp),TMP=str(temp))
 argv=['run',str(title),'--execute','--console','series-x','--stream-budget','2800']
 check('LARP_TIMELINE_PATH' not in opts and 'LARP_TIMELINE_V2' not in opts,'Timeline inesperada')
 for k,v in dict(LARP_FRAME_RATE='40',LARP_FRAME_GENERATION='off',LARP_XESS_FG='0',LARP_RR='off',LARP_DLSS_PRESET='K',LARP_UPSCALER='dlss',LARP_RESOLUTION='1920x1080',LARP_S31_REFILL='1',LARP_S31_WATCH_BATCH='1' if profile=='CPU' else '0',LARP_S31_FIT='0',LARP_S31_COPY_ISLANDS='0',LARP_NVPROFILE_READONLY='1',LARP_CARD_TIMES='1',LARP_TITLE_PRESENT_RAW='1').items():check(opts[k]==v,k)
 data=dict(profile=profile,variant='manual-97d2813-gpu',telemetry_ms=250,adapter=adapter,exe=str(exe),sha256=w.sha(exe),args=argv,env=opts,free=free,watchdog_s=14400,journal_found=journal.is_file(),journal_rows=len(journal.read_bytes().splitlines())-1 if journal.is_file() else 0)
 if dry:return probe(data)
'''
src+=oldsrc[oldsrc.index(" lock=Path("):].replace('manual otimizado GPU ','manual 97d2813 GPU ')
src=src.replace('REV_ID',manifest['revisao']).replace('SAMPLER_ID',sha(support/'nv-sample.py'))
compile(src,'launch.py','exec')
write(support/'launch.py',src)
ps=(old/'Otimizado/suporte/start-gpu.ps1').read_text(encoding='utf-8-sig')
ps=ps.replace("[ValidateSet('02')]","[ValidateSet('B','CPU')]").replace("(Split-Path -Parent $root)","$root").replace('launch-gpu.py','launch.py').replace('Sant3-P0-GPU-','Sant-97d2813-')
ps=ps[:ps.index('Write-Host "Sant-VI')] + '''Write-Host "Sant-VI 3.1 | 97d2813 | $ProfileId | 40 FPS, DLSS Quality K, FG off | NVML/GPM 250 ms"
Write-Host "Save privado em $dir. Verificando arquivos. Mantenha a janela aberta."
''' + ps[ps.index('& $queue -Frente'):]
write(support/'start.ps1',ps)
cmd=(old/'Otimizado/04 - P0 Otimizado - 40 FPS - Telemetria GPU.cmd').read_text(encoding='utf-8-sig')
cmd=cmd.replace('..'+chr(92)+'temporarios','temporarios').replace('..'+chr(92)+'partida','partida').replace('start-gpu.ps1','start.ps1').replace('pwsh.exe -NoProfile','"%LOCALAPPDATA%'+chr(92)+'Microsoft'+chr(92)+'WindowsApps'+chr(92)+'pwsh.exe" -NoProfile')
for profile,label in [('B','01 - Sant-VI 3.1 - B - 40 FPS - GPU'),('CPU','02 - Sant-VI 3.1 - B + WATCH_BATCH - 40 FPS - GPU')]:
 write(dest/(label+'.cmd'),cmd.replace('-ProfileId 02','-ProfileId '+profile).replace(chr(10),chr(13)+chr(10)).encode('ascii'))
print('OK',sha(pkg/'manifesto.json'))
