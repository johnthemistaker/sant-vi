"""Autonomous, scoped playback for the private benchmark only. No keyboard hooks."""
from session import *
from percurso import Atlas,Inspect,tape,describe,match,gray,cv,np,GATES,ref,runs,path as shot
from PIL import ImageGrab
from verify_seed import seed_ok
from trial import inputs
from segment import segment
import zipfile
scans={'w':0x11,'s':0x1f,'a':0x1e,'d':0x20,'r':0x2a}
class Recorder:
 def __init__(self,pid,logs):
  self.pid=pid;self.h=w.window(pid);self.held=set();self.logs=logs;self.start=time.perf_counter()
 def owns(self):
  return bool(self.h and w.getfg()==self.h and w.owner(self.h)==self.pid and w.shown(self.h))
 def record(self,kind,**data):
  item=dict(t=round(time.perf_counter()-self.start,6),unix_us=time.time_ns()//1000,pid=self.pid,event=kind,**data)
  with (self.logs/'route.jsonl').open('a',encoding='utf8') as f:print(json.dumps(item,separators=(',',':')),file=f)
 def key(self,k,up):
  check(k in scans and (up or self.owns()),'focus')
  item=Input(1,KBD(0,scans[k],8+2*int(up),0,0),0)
  w.check(w.U.SendInput(1,C.byref(item),C.sizeof(item))==1)
  if up:self.held.discard(k)
  else:self.held.add(k)
  self.record('up' if up else 'down',key=k)
 def release(self):
  for k in sorted(self.held):
   try:self.key(k,True)
   except Exception:
    if k in self.held:self.key(k,True)
 def apply(self,keys,dx=0,source='recorded'):
  check(self.owns(),'focus')
  want=set(keys) if keys!='idle' else set()
  check(want<=set(scans) and abs(dx)<=2300,'action out of range')
  for k in sorted(self.held-want):self.key(k,True)
  for k in sorted(want-self.held):self.key(k,False)
  if dx:
   steps=30 if source=='recorded' else 8
   done=0;at=time.perf_counter()-self.start
   try:
    for n in range(1,steps+1):
     check(self.owns(),'focus')
     to=round(dx*n/steps)
     w.U.mouse_event(1,to-done,0,0,0);done=to
     time.sleep(.012)
   finally:self.record('turn',dx=done,begin=at,source=source)
  self.record('state',keys=keys,source=source)
 def snap(self):
  check(self.owns(),'focus')
  C.windll.user32.SetThreadDpiAwarenessContext(C.c_void_p(-4))
  r=W.RECT();p=W.POINT(0,0)
  check(w.U.GetClientRect(self.h,C.byref(r)) and w.U.ClientToScreen(self.h,C.byref(p)) and r.right>500 and r.bottom>300,'client')
  im=ImageGrab.grab(bbox=(p.x,p.y,p.x+r.right,p.y+r.bottom),all_screens=True)
  check(self.owns(),'focus')
  im.thumbnail((768,432))
  return im
class Route:
 interval_ms=50
 def __init__(self):
  self.base=monitor(590);self.rec=None;self.atlas=Atlas();self.track=Inspect()
  self.tape=read(lab/'evidence/tape.json')
  self.frames={int(k):v for k,v in self.tape['frames'].items()}
  for i in range(1,105):
   check(sha(shot(ref,i))==self.tape['sha256'][str(i)],'reference changed')
   self.atlas.load(i)
  self.approach=tape('s3-rua2')
  # Aim through the middle of the opening rather than grazing its left post.
  self.early={i:describe(gray(shot('s3-rua2',i))) for i in range(1,32)}
  # Import the only previously observed successful launch-to-intersection
  # sequence. Reuse actual pressed durations, including input latencies.
  recorded=[json.loads(l) for l in (runs/'s3-replay04/logs/route.jsonl').read_text().splitlines()]
  actions=[a for a in recorded if a['event']=='state' and a['source']=='recorded' and a['t']<66]
  self.steps=[]
  for a in actions:
   t=a['t']
   turn=next((v for v in recorded if v['event']=='turn' and v['source']=='recorded' and 0<=t-v['t']<.05),None)
   self.steps.append(dict(at=turn['begin'] if turn else t,keys=a['keys'],dx=turn['dx'] if turn else 0))
  assert len(self.steps)==12
  # Apply only the two camera alignments from the stationary parking view.
  self.steps[9]['dx']+=sum(v['dx'] for v in recorded if v['event']=='turn' and 42<v['t']<45.85)
  self.ready_cross=False
  self.input_due=0
  self.next=0;self.begin=None;self.cut=0;self.shift=0;self.last=-10;self.serial=0;self.lastpos=0;self.progress=0;self.previous=None;self.blocked=0;self.frozen=0;self.correction=0;self.corrected=-8;self.prev_dx=[];self.result=None;self.startok=False;self.passed=set();self.first_event=0;self.posts=[];self.side=1;self.door_bias=0;self.clear=False;self.recover=0;self.until=0;self.actions=[]
 def cleanup(self):
  if self.rec:self.rec.release()
 def stop(self,reason):
  self.cleanup()
  valid=bool(reason=='finish' and self.track.valid() and self.startok)
  self.result=dict(ok=valid,reason=reason if not(valid==False and reason=='finish') else 'path_quality',points=self.track.points,verified=len(self.track.fit),captures=self.serial,correction=self.correction,approach=sorted(self.passed))
  self.rec.record('finish',**self.result)
  put(self.rec.logs/'route-result.json',self.result)
  mark(self.rec.logs,'sample_end' if valid else 'route_invalid '+self.result['reason'])
  return True
 def __call__(self,pid,logs,t):
  if self.rec is None:
   if self.base(pid,logs,t):return True
   if not (logs/'start.png').is_file():return False
   put(logs/'approach.json',self.steps);self.rec=Recorder(pid,logs);self.begin=time.perf_counter();mark(logs,'street_observer')
  try:return self.tick()
  except Exception as e:
   if self.result is not None:raise
   return self.stop(str(e))
 def tick(self):
  r=self.rec
  if not r.owns():return self.stop('focus')
  now=time.perf_counter()-self.begin
  if now>340:return self.stop('route_timeout')
  pos=now-self.shift
  # A bollard at the deck exit can arrest forward movement without
  # freezing the game. Block the next turn until the roof has cleared.
  if self.next==8 and self.steps[8]['at']<=pos and not self.clear:
   if self.actions:
    if now<self.until:return False
    keys,duration=self.actions.pop(0)
    r.apply(keys,0,'exit_recovery')
    self.until=now+duration
    if not self.actions:
     self.shift=now-self.steps[8]['at']+1.75
     self.last=now-1
    return False
   if self.recover>=2:return self.stop('exit_obstacle')
   self.recover+=1
   self.actions=[('s',.7),('wa' if self.side<0 else 'wd',.94),('w',3.15),('idle',0)]
   return False
  if self.next==10 and self.steps[10]['at']<=pos and not self.ready_cross:
   if pos-self.steps[10]['at']>6:return self.stop('parking_obstacle')
  elif self.next<12 and self.steps[self.next]['at']<=pos:
   check(self.startok,'wrong_spawn')
   e=self.steps[self.next]
   if self.next==8:check('deck_exit' in self.passed,'wrong_deck')
   if self.next==10:check('parking' in self.passed,'wrong_parking')
   if self.next==11:check('cross' in self.passed,'wrong_cross')
   if self.next==10 and pos>e['at']:self.shift+=pos-e['at']
   if self.next==6 and self.posts:
    right=float(np.median(self.posts[-3:]))
    target=max(-68,min(202,round(1.52*(right-375))))
    self.door_bias=target-e['dx']
    self.steps[8]['dx']-=self.door_bias
    self.side=-1 if right<385 else 1
    r.record('opening',right=right,turn=target)
    e['dx']=target
   mark(r.logs,'street replay%02d %s 0 %d'%(self.next,e['keys'],e['dx']))
   r.apply(e['keys'],e['dx']);self.next+=1;self.corrected=now;self.prev_dx.clear()
   if self.next==12:self.lastpos=39;self.progress=now
   return False
  # Never begin a costly landmark search across a scheduled release.
  if self.next<12 and 0<self.steps[self.next]['at']-pos<.70:return False
  if now-self.last<.92:return False
  self.last=now
  img=r.snap();self.serial+=1
  idx=self.serial
  mark(r.logs,'capture %04d'%idx)
  g=gray(np.array(img.convert('L')))
  img.save(r.logs/('rua%04d.jpg'%idx),quality=84)
  if self.previous is not None:
   diff=cv.absdiff(g,self.previous)
   static=float(np.mean(diff[mask_roi]))<.32
   if static and r.held:
    self.frozen+=now-self.prev_time;self.shift+=now-self.prev_time;self.progress+=now-self.prev_time;self.prev_time=now
    if self.frozen>22:return self.stop('unresponsive')
    r.record('unchanged',image=idx,elapsed=self.frozen);return False
   self.frozen=0
  self.previous=g;self.prev_time=now
  if self.next in (6,7):
   x=right_post(g)
   if x is not None:
    if self.next==6:self.posts.append(x)
    elif x<335:self.side=-1
    elif x>462:self.side=1
  if self.next==8 and not self.clear:
   self.clear=roof_clear(g)
   r.record('exit_check',image=idx,clear=self.clear)
  if self.next<12:
   f=describe(g)
   k=min(self.approach['frames'],key=lambda x:abs(self.approach['frames'][x]-pos))
   early,step=max((match(f,desc),i) for i,desc in self.early.items() if abs(i-k)<=3)
   if early[0]>=10 and abs(early[1])<=145:
    if 12<=step<=18:self.passed.add('deck_exit')
    if 22<=step<=26:self.passed.add('parking')
    if 27<=step<=31:self.passed.add('cross')
   if pos<24:loc=(step,*early)
   else:loc=self.atlas.locate(g,24 if pos<38 else (31 if self.next<11 else 36),31 if pos<38 else (35 if self.next<11 else 39))
  else:
   loc=self.atlas.locate(g,self.lastpos-3,self.lastpos+5)
  j,quality,dx,scale,count=loc
  good=quality>=9 and abs(dx)<=175
  r.record('scene',image=idx,ref=j,score=quality,dx=dx,scale=scale,inliers=count,step=self.next)
  if self.next==0:
   if j<=5 and quality>=22 and abs(dx)<60 and .84<scale<1.16:self.startok=True
   if now>3 and not self.startok:return self.stop('wrong_spawn')
  if good:
   for low,high,label in [(20,27,'deck_exit'),(32,35,'parking'),(36,39,'cross'),(40,48,'workshop')]:
    if pos>=24 and low<=j<=high:self.passed.add(label)
  if self.next<12:
   if self.next==10 and ((j in (34,35) and quality>=13 and scale>=.82 and abs(dx)<114) or
                         (step in (25,26) and early[0]>=15 and early[2]>=.88 and abs(early[1])<105)):
    self.ready_cross=True
   if early[0]>=18 and abs(early[1])>24 and abs(early[1])<155 and self.next in (10,11) and now-self.corrected>2:
    self.adjust(now,early[1],55)
   return False
  if good and j>self.lastpos and j<=self.lastpos+5:
   self.progress=now;self.lastpos=j
  if self.lastpos>=46:
   if 'workshop' not in self.passed:return self.stop('missed_workshop')
   old=len(self.track.points)
   self.track.feed(now,loc,idx)
   if len(self.track.points)>old:
    r.record('gate',label=self.track.points[-1][0],image=idx,ref=j)
    img.save(r.logs/('rua%04d.png'%idx),compress_level=1)
   if self.track.valid():
    # Keep the process active for one more raw block. This time is outside
    # the two photographed timestamps used for all frame statistics.
    self.cleanup()
    r.record('drain',image=idx)
    time.sleep(7)
    check(r.owns(),'focus at drain')
    return self.stop('finish')
   if len(self.track.points)<len(GATES) and self.lastpos>GATES[len(self.track.points)][1]+5:return self.stop('missed_gate')
  # Timed turns establish the initial street. After that follow the visual
  # heading of the closest photographed frame instead of accumulating yaw.
  if good and abs(dx)<155 and now-self.corrected>1.45:
   if abs(dx)>14 and quality>=12:self.adjust(now,dx,76)
  if now-self.progress>14:return self.stop('no_landmark_progress')
  return False
 def adjust(self,now,dx,bound):
  amount=max(-bound,min(bound,round(dx*.82)))
  check(self.correction+abs(amount)<=2600,'steering_limit')
  self.rec.apply(''.join(sorted(self.rec.held)) or 'idle',amount,'visual')
  self.correction+=abs(amount);self.corrected=now
mask_roi=np.zeros((324,576),bool);mask_roi[12:245,35:-35]=1;mask_roi[120:,180:350]=0


def right_post(g):
 # In the covered deck, the signs on the right support cast narrow,
 # continuous dark bands. Ignore the actor in the centre-left.
 import itertools
 coverage=(g[64:160,:]<16).mean(axis=0)
 bars=[int(q[-1]) for on,group in itertools.groupby(range(278,556),key=lambda j:coverage[j]>.82)
       if on and 4<=len(q:=list(group))<=32]
 return max(bars,default=None)

def roof_clear(g):
 return float((g[:50]<50).mean())<.60 and float(g[:30,130:440].mean())>34

def cached_control(dest):
 arc=lab/'arquivo-bancada/sant-control-warm.zip'
 pin=read(arc.with_suffix('.json'));inventory=read(runs/'sant-control-rua/inicio.json')
 check(sha(arc)==pin['archive_sha256'],'control archive')
 with zipfile.ZipFile(arc) as z:
  check(set(z.namelist())==set(pin['files']),'archive list')
  for name,h in pin['files'].items():
   file=dest/name
   check(name.startswith('cache/') and file.resolve().is_relative_to(dest/'cache') and inventory[name][1]==h,'control key')
   file.parent.mkdir(parents=True,exist_ok=True)
   with z.open(name) as a,file.open('xb') as b:shutil.copyfileobj(a,b)
   check(sha(file)==h,'control hash')
 clone(control,dest,['data'],{k:v for k,v in inventory.items() if k.startswith('data/')})
 put(dest/'inicio.json',inventory)
def boot(name,arm):
 processcheck()
 check(re.fullmatch('(?:s3|sant-control)-replay[0-9]{2}',name) and arm in ['A','B','40'],'scope')
 check(shutil.disk_usage(ssd).free>6.45*2**30 and shutil.disk_usage(lab).free>15*2**30,'space')
 mode='control' if arm=='B' else 'test'
 base=ssd/'controle' if arm=='B' else ssd/'builds/ee54fe9-route'
 if arm=='B':
  for it in read(f25/'AB/candidata/manifest.json')['files']:check(sha(base/it['name'])==it['sha256'].lower(),'control')
 else:
  seed_ok(runs/'s3-rua2')
  for file,h in read(base/'files.json').items():check(sha(base/file)==h,file)
  check(sha(base/'resident.s3')==read(lab/'evidence/plan-route.json')['sha256'],'plan')
 route=Route()
 dest=runs/name;mkdir(dest);mkdir(dest/'temp');logs=dest/'logs';mkdir(logs)
 if arm=='B':cached_control(dest)
 else:
  inputs(runs/'s3-rua2',dest)
  check(read(dest/'inicio.json')==read(runs/'s3-confirm40/inicio.json'),'different seed')
 verify_data(dest);processcheck()
 exe=base/'bin/vodka.exe';chain(exe)
 env,opts=env_for(dest,base,mode,block=64,alias=1,profile=40 if arm=='40' else 30,diag=arm=='40')
 args=['run',str(title()),'--execute','--console','series-x','--stream-budget','2800']
 put(logs/'config.json',dict(exe=str(exe),sha256=sha(exe),mode=mode,env=opts,args=args,auto=True,timeout=820,route=sha(lab/'evidence/tape.json'),driver=sha(Path(__file__)),vision=sha(lab/'percurso.py')))
 try:code=w.run(exe,args,dest,env,logs,820,route,140)
 finally:route.cleanup()
 guard()
 end=read(logs/'exit.json')
 check(code in (0,1) and end['reason']=='close' and end['before']==end['after']==w.drs(),'watchdog')
 if not route.result or not route.result['ok']:
  print('INVALID',name,route.result,flush=True);return False
 if mode=='test':seed_ok(dest)
 z=segment(name,route.track.points[0][1],route.track.points[-1][1])
 check(z['discontinuities']==0 and abs(z['seconds_wall']-z['seconds'])<1 and z['samples']>3 and z['drops']==0 and not z['errors'],'quality')
 check(max(x[4] for x in z['readings'])-min(x[4] for x in z['readings'])>0,'no streaming evidence')
 put(lab/'evidence'/(name+'-route.json'),z)
 print('VALID',name,*(round(z[k],2) for k in ('seconds','fps','p95','p99','worst','gt100','gt500','gt1000','local_peak','margin')),flush=True)
 return True
if __name__=='__main__':sys.exit(0 if boot(*sys.argv[1:]) else 3)

