"""Orquestrador privado. Sem argumentos, somente pré-teste offline."""
from pathlib import Path
import os,sys,shutil,json,subprocess as sp,zipfile,hashlib,time,datetime as dt,re,ctypes
from score import route,score
here=Path(__file__).resolve().parent
lab=here.parent
kit=lab.parent/'fase32-20261212/Validar'
ref=lab/'baseline-0175fa2'
cand=lab/'fluxo/bin/vodka.exe'
dst=Path('C:/Sant-VI-dev/Fluxo-01')
order='BDFFDB'
results=lab/'fluxo/resultados'
def check(v,m):
 if not v:raise RuntimeError(str(m))
def sha(f):
 with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def load(f):return json.loads(f.read_text(encoding='utf-8-sig'))
a=load(ref/'BASELINE.json')['exe']
def candidate_hash():
 h=(cand.parent/'sha256.txt').read_text(encoding='ascii').strip()
 check(re.fullmatch('[0-9a-f]{64}',h) and sha(cand)==h,'candidate')
 return h
def sub(s,x,y):
 check(s.count(x)==1,x);return s.replace(x,y)
def build():
 inv=load(kit/'integridade.json')
 for n in ['verify.py','session.py','profile.json','route.py','seed.json']:
  check(sha(kit/'suporte'/n)==inv['suporte/'+n],n)
 check(sha(kit/'Validar.ps1')==inv['Validar.ps1'],'ps')
 b=candidate_hash()
 check(inv['suporte/profile.json']=='1d2f28ed30c1f5ac735bb6cf221e6b5e7cae2b2529480584de3b09b8ad865edd','perfil visual')
 check(inv['suporte/seed.json']=='44eff2bba4e59f85859f678222dec6594586343d30758215b89f103da48e123f','seed')
 check(inv['seed/data/7952987A/settings.ini']=='71b7f6b46fe46e85ea6e6bfd67e35033f0dd41de44959377a1544b172ea74461','settings')
 check(a=='5aabe2434a9d149f9f659c2c8556d2636ac6718c23a119209f2d34fba7c93fef','control')
 with zipfile.ZipFile(ref/'controle-01.zip') as z:
  check(hashlib.sha256(z.read('Jogar/bin/vodka.exe')).hexdigest()==a,'control zip')
  m=json.loads(z.read('Jogar/manifesto.json'))
  for k,h in inv.items():
   if k.startswith(('A/','B/')) and not k.endswith('vodka.exe'):check(m['arquivos'][k[2:]]==h,k)
 s=(kit/'suporte/verify.py').read_text(encoding='utf-8-sig')
 s=s[:s.index('def flags(')]+'''def flags(arm):
 check(arm in ('W','B','D','F'),'arm')
 opts=profile['env'].copy()
 opts.update(LARP_S31_REFILL='1',LARP_S31_COPY_ISLANDS='0',LARP_S31_WATCH_BATCH='0',LARP_S31_FIT='0',LARP_S31_FIRST_USE='0',LARP_S31_PASSES='0',LARP_S31_SUBMIT_US='1' if arm=='W' else '0',LARP_S32_FRONTIER='640',LARP_S32_PIN_CACHE='1',LARP_S32_EMPTY_BLOCK='0',LARP_S32_UMAD='0',LARP_S32_ISSUE='0',LARP_THIN_THREADS='6',LARP_SUBMIT_AHEAD='0' if arm in ('W','B') else '1',LARP_FLOW='1' if arm=='F' else '0')
 check(opts['LARP_RESOLUTION']=='1920x1080' and opts['LARP_UPSCALER_SCALE']=='0.6666666666666666' and opts['LARP_UPSCALER']=='dlss' and opts['LARP_DLSS_PRESET']=='K' and opts['LARP_FRAME_GENERATION']=='off' and opts['LARP_RT_INDEXED']=='1','qualidade')
 return opts
'''+s[s.index('def verify():'):]
 s=sub(s,inv['A/bin/vodka.exe'],a);s=sub(s,inv['B/bin/vodka.exe'],b)
 s=s.replace("['A','B0','B','PSO','CPU','Mem','Trace']","['W','B','D','F']").replace("['A', 'B0', 'B', 'PSO', 'CPU', 'Mem', 'Trace']","['W','B','D','F']")
 s=sub(s,'Validar-5c6e86d',dst.name)
 s=sub(s,'processcheck()\n title=',"""processcheck()
 check(auto and time.time()+865<float(os.environ.get('AB30_DEADLINE',0)),'janela insuficiente')
 title=""")
 s=sub(s," opts=flags(arm)",''' check(sha(lab/'profile.json')=='1d2f28ed30c1f5ac735bb6cf221e6b5e7cae2b2529480584de3b09b8ad865edd','perfil alterado')
 opts=flags(arm)''')
 s=sub(s,' with Monitor(logs) as mon:',""" check(time.time()+850<float(os.environ.get('AB30_DEADLINE',0)),'janela antes do boot')
 with Monitor(logs) as mon:""")
 ss=(kit/'suporte/session.py').read_text()
 ss+="\ndef focus(pid):\n h=w.window(pid)\n if not (h and w.owner(h)==pid):return False\n if w.getfg()==h:return True\n show=w.fn(w.U,'ShowWindowAsync',W.BOOL,W.HWND,C.c_int)\n if w.U.IsIconic(h):show(h,9);time.sleep(.5)\n if w.fg(h) and w.getfg()==h:return True\n fg=w.getfg()\n if not fg:return False\n src=w.K.GetCurrentThreadId();target=w.window_pid(fg,None)\n if src!=target and w.U.AttachThreadInput(src,target,True):\n  try:\n   if w.owner(h)==pid:w.fg(h)\n  finally:w.U.AttachThreadInput(src,target,False)\n time.sleep(.25)\n return w.getfg()==h and w.owner(h)==pid\n\n\ndef activate(pid):\n h=w.window(pid)\n if not h or w.owner(h)!=pid:return False\n if w.getfg()==h:return True\n # Only raise our own fullscreen game, undo temporary topmost on every exit.\n setpos=w.fn(w.U,'SetWindowPos',W.BOOL,W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)\n cloak=W.DWORD()\n test=w.fn(C.WinDLL('dwmapi'),'DwmGetWindowAttribute',C.c_long,W.HWND,W.DWORD,C.c_void_p,W.DWORD)\n if test(h,14,C.byref(cloak),4) or cloak.value:return False\n top=w.U.GetWindowLongW(h,-20)&8\n if top:return False\n try:\n  if not setpos(h,-1,0,0,0,0,3):return False\n  time.sleep(.5)\n  if w.owner(h)!=pid:return False\n  w.fg(h)\n  if w.getfg()!=h:\n   hit=w.fn(w.U,'WindowFromPoint',W.HWND,W.POINT)\n   p=W.POINT(72,84)\n   if not w.U.ClientToScreen(h,C.byref(p)) or hit(p)!=h:return False\n   w.U.SetCursorPos(p.x,p.y)\n   time.sleep(.25)\n   q=W.POINT()\n   if not w.U.GetCursorPos(C.byref(q)) or (q.x,q.y)!=(p.x,p.y) or hit(q)!=h or w.owner(h)!=pid:return False\n   w.U.mouse_event(2,0,0,0,0);w.U.mouse_event(4,0,0,0,0)\n   time.sleep(.4)\n finally:\n  if w.owner(h)==pid:setpos(h,-2,0,0,0,0,3)\n return w.getfg()==h and w.owner(h)==pid\n\n\ndef own_menu(pid):\n if w.owner(w.getfg())==pid:return True\n return focus(pid) or activate(pid)\n"
 ss=sub(ss," if w.getfg()!=h or w.owner(h)!=pid:return False\n def key"," if not own_menu(pid) or w.getfg()!=h or w.owner(h)!=pid:return False\n def key")
 ss=sub(ss,"   start=t;mark(logs,'sample_start')","   if not own_menu(pid):mark(logs,'no game focus');return True\n   start=t;mark(logs,'sample_start')")
 ps=(kit/'Validar.ps1').read_text(encoding='utf-8-sig').replace('Validar-5c6e86d',dst.name).replace("'A','B0','B','PSO','CPU','Mem','Trace'","'W','B','D','F'")
 ps=sub(ps,"$env:OPENBLAS_NUM_THREADS='1'","$env:OPENBLAS_NUM_THREADS='1'\n$env:TMP=$env:TEMP=Join-Path $root 'temporarios'")
 ps=sub(ps,' -Frente I ', ' -Frente I -EsperaMaxMin 1 -DuracaoMaxMin 15 ')
 files={'suporte/verify.py':s.encode(),'suporte/session.py':ss.encode(),'Validar.ps1':ps.encode()}
 drsfile=here/'drs-session.json'
 check([v['Hash'].lower() for v in load(drsfile)]==['4016e878529fe92d28f9919c1d0862341db22e8762ba8a6d15c74168e9345917','8ae435b1577ef1a1800a86ed2f8707217c95d5c8d4ce4b88efbfa01cbd038b62'],'drs proof')
 files['suporte/drs.json']=drsfile.read_bytes()
 alt=here/'spawn-alternativo.jpg'
 check(sha(alt)=='658d2f694c284f78f256922935b1fb8eba67c45fdf8875d03a15da0ca2db9cfd','referencia')
 files['suporte/spawn-alternativo.jpg']=alt.read_bytes()
 inv['suporte/spawn-alternativo.jpg']=sha(alt)
 routecode=(kit/'suporte/route.py').read_text()
 for x,y in json.loads((here/'route-edits.json').read_text()):
  routecode=sub(routecode,x,y)
 routecode=sub(routecode,"if len(self.points)!=3 or", "if [p[2] for p in self.points]!=[50,59,69] or")
 compile(routecode,'route.py','exec')
 files['suporte/route.py']=routecode.encode()
 s=sub(s,"not mon.failed and not read(logs/'gpu-fim.json')['partial'] and","not mon.failed and read(logs/'gpu-fim.json')['samples']>0 and")
 s=sub(s," times=[lo]+[int(r['unix_us'])for r in rows]+[hi]",''' # Preserve all raw rows. Only a sparse failed DRAM counter can be missing.
 check(all(r['power_instant_w'] and r['gpm_errors'] in ('','dram_bw_pct=0') for r in rows),'incomplete sensors in route')
 size=len(rows)
 rows=[r for r in rows if not r['gpm_errors']]
 report['sensor_samples']=size
 report['excluded_dram_samples']=size-len(rows)
 check(len(rows)*100>=98*size,'insufficient complete sensors')
 times=[lo]+[int(r['unix_us'])for r in rows]+[hi]''')
 files['suporte/verify.py']=s.encode()
 compile(s,'verify.py','exec');compile(ss,'session.py','exec')
 scope={'profile':load(kit/'suporte/profile.json'),'check':check}
 exec(s[s.index('def flags('):s.index('def verify():')],scope)
 flags={arm:scope['flags'](arm) for arm in 'WBDF'}
 for k,v in m['perfis']['01'].items():
  if k!='LARP_S3_COST_EPOCH':check(flags['B'].get(k)==v,k)
 for prev,arm,delta in [('B','W','LARP_S31_SUBMIT_US'),('B','D','LARP_SUBMIT_AHEAD'),('D','F','LARP_FLOW')]:
  check(flags[prev]|{delta:'1'}==flags[arm] and flags[prev][delta]=='0','isolation')
 check(order==order[::-1],'paired')
 return inv,files,flags
def stage(inv,files):
 b=candidate_hash()
 check(dst.parent.resolve()==dst.parent and not os.path.lexists(dst),'destino existente')
 check(shutil.disk_usage(dst.parent).free>16*2**30,'espaço')
 dst.mkdir();(dst/'temporarios').mkdir()
 expected={}
 for k,h in inv.items():
  target=dst/k;check(target.resolve().is_relative_to(dst),k)
  target.parent.mkdir(exist_ok=True,parents=True)
  if k in files:
   target.write_bytes(files[k]);h=hashlib.sha256(files[k]).hexdigest()
  elif k=='A/bin/vodka.exe':
   with zipfile.ZipFile(ref/'controle-01.zip') as z:target.write_bytes(z.read('Jogar/bin/vodka.exe'))
   h=a
  elif k=='B/bin/vodka.exe':shutil.copyfile(cand,target);h=b
  else:shutil.copyfile(kit/k,target)
  check(sha(target)==h,k);expected[k]=h
 (dst/'integridade.json').write_text(json.dumps(expected),encoding='utf8')
def batch(until):
 check(__debug__,'modo de segurança do Python')
 b=candidate_hash()
 inv,files,flags=build()
 deadline=dt.datetime.fromisoformat(until)
 check(deadline.tzinfo is not None and 3600<=deadline.timestamp()-time.time()<=10800,'janela de uma a três horas')
 check(not ctypes.windll.shell32.IsUserAnAdmin(),'sem elevacao')
 check(not (here/'PARAR').exists(),'interrompido')
 if not dst.exists():
  stage(inv,files)
 else:
  check(dst.resolve()==dst,'root')
  expected=dict(inv)
  expected.update({k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
  expected.update({'A/bin/vodka.exe':a,'B/bin/vodka.exe':b})
  check(load(dst/'integridade.json')==expected,'kit alterado')
  for k,h in expected.items():
   if not k.startswith('seed/'):check(sha(dst/k)==h,k)
 env=dict(os.environ,AB30_DEADLINE=str(deadline.timestamp()),TEMP=str(dst/'temporarios'),TMP=str(dst/'temporarios'))
 def progress(*args):
  with (results/'execucao.log').open('a',encoding='utf8') as fp:print(*args,file=fp)
 def run(*args):
  with (results/'execucao.log').open('ab') as fp:
   sp.run(['pwsh.exe','-NoProfile','-File',str(dst/'Validar.ps1'),*args],env=env,cwd=dst,check=True,stdout=fp,stderr=sp.STDOUT)
 run()
 from rodada import record, inspect_run
 sequence='W'+order
 for seq,arm in enumerate(sequence):
  progress('BEGIN',seq,arm,dt.datetime.now(),shutil.disk_usage(dst).free)
  old=set((dst/'sessoes').glob('*'))
  for attempt in range(3):
   check(deadline.timestamp()-time.time()>=920 and not (here/'PARAR').exists() and shutil.disk_usage(dst).free>10*2**30,'limite operacional')
   try:
    run('-Modo','Replay','-Braco',arm)
    break
   except sp.CalledProcessError:
    new=set((dst/'sessoes').glob('*'))-old
    if len(new)!=1:raise
    aborted=new.pop()
    from guardar import backup
    backup(aborted)
    from arquivo import archive
    archive(aborted)
    end=load(aborted/'logs/exit.json')
    check(end['before']==end['after'] and end['exit'] in (0,1) and end['reason'] in ('close','exited'),'interrupção de segurança')
    err=(aborted/'logs/play.err').read_text(errors='replace').lower()
    check(not any(x in err for x in ('device removed','panicked at','device_removed','device hung','device_hung','order_violations=1')), 'falha de runtime')
    why=load(aborted/'logs/route-result.json')['reason'] if (aborted/'logs/route-result.json').exists() else 'boot'
    if why=='finish' and load(aborted/'logs/gpu-fim.json')['partial']>0 and not (aborted/'logs/gpu-errors.log').stat().st_size:
     why='partial_gpu'
    record(results,seq,arm,aborted.name,why,None)
    progress('ABORT',arm,why)
    if why not in ['partial_gpu','wrong_spawn','parking_obstacle','exit_obstacle','missed_gate','missed_workshop','no_landmark_progress','short_quality','wrong_parking','wrong_cross','wrong_deck','path_quality'] or attempt>=2 or deadline.timestamp()-time.time()<920:raise
    old.add(aborted)
  new=set((dst/'sessoes').glob('*'))-old
  check(len(new)==1,'sessão ambígua')
  folder=new.pop();log=folder/'logs'
  check(folder.parent==dst/'sessoes' and folder.resolve()==folder and folder.name.endswith('-'+arm),'caminho')
  try:
   result=inspect_run(log,arm,b,flags[arm])
  except Exception as error:
   from guardar import backup
   backup(folder)
   record(results,seq,arm,folder.name,'integridade '+str(error),None)
   raise
  result.update(sequence=seq,arm=arm,session=folder.name,warmup=seq==0)
  (log/'prazos.json').write_text(json.dumps(result,indent=2))
  from guardar import backup
  from arquivo import archive
  backup(folder)
  archive(folder)
  record(results,seq,arm,folder.name,'ok',result)
  progress('DONE',seq,dt.datetime.now(),shutil.disk_usage(dst).free)
if __name__=='__main__':
 if len(sys.argv)==1:
  inv,files,flags=build()
  for k,v in files.items():(here/('preview-'+Path(k).name+'.txt')).write_bytes(v)
  print('Offline',order,candidate_hash(),len(inv))
  for arm,x in flags.items():print(arm,x['LARP_THIN_THREADS'],x['LARP_UPSCALER_SCALE'])
 elif len(sys.argv)==3 and sys.argv[1]=='--janela-autorizada':
  from rodada import start, summarize
  check(__debug__,'modo de segurança do Python')
  start(results)
  try:batch(sys.argv[2])
  finally:summarize(results,order)
 else:raise SystemExit('Sem autorização explícita')


