from session import *
# Closed set of walking controls. Never interact with a different process.
def walk(observer,name):
 keys={'w':0x11,'a':0x1e,'s':0x1f,'d':0x20,'r':0x2a}
 file=lab/(name+'.walk')
 state=set();started=None;due=0;old='';serial=0;last=-10;lost=0
 def keyboard(k,up):
  x=Input(1,KBD(0,keys[k],8+2*up,0,0),0)
  w.check(w.U.SendInput(1,C.byref(x),C.sizeof(x))==1)
 def release():
  for k in state.copy():keyboard(k,1);state.remove(k)
 def step(pid,logs,t):
  nonlocal started,due,old,serial,last,lost
  if started is None:
   if observer(pid,logs,t):return True
   if not (logs/'start.png').exists():return False
   started=t;mark(logs,'street_observer')
  h=w.window(pid)
  if not h or w.owner(h)!=pid or w.getfg()!=h:
   release();lost+=1
   if lost==1:mark(logs,'focus_lost')
   if lost>50:return True
   return False
  if lost:mark(logs,'focus_back');lost=0
  if t-started>540:
   release();mark(logs,'street_limit');return True
  if state and t>=due:release();mark(logs,'idle')
  msg=file.read_text(encoding='utf-8-sig').strip() if file.is_file() else ''
  if msg and msg!=old and len(msg.split())==4:
   old=msg
   tag,action,secs,turn=msg.split()
   if action=='end':
    release();photo(pid,logs,'end');mark(logs,'sample_end');return True
   check(action in ('idle','w','s','a','d','wa','wd','sa','sd','wr','sr','ar','dr','war','wdr'),'movement')
   secs=float(secs);turn=int(turn);check(0<=secs<=150 and abs(turn)<=2300,'time')
   want=set(action) if action!='idle' else set()
   for k in state-want:keyboard(k,1);state.remove(k)
   mark(logs,'street '+msg)
   for k in want-state:
    if w.getfg()!=h or w.owner(h)!=pid:release();return True
    keyboard(k,0);state.add(k)
   if turn:
    # Small relative horizontal movements for the in-game camera.
    for i in range(30):
     if w.getfg()!=h or w.owner(h)!=pid:release();return True
     w.U.mouse_event(1,round((i+1)*turn/30)-round(i*turn/30),0,0,0)
     time.sleep(.012)
   due=t+secs
  if t-last>=2.0:
   last=t;serial+=1
   photo(pid,logs,'rua%04d'%serial)
   mark(logs,'capture %04d'%serial)
  return False
 return step,release

