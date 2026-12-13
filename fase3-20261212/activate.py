import watch as w,ctypes as C,ctypes.wintypes as W,time
def activate(pid):
 h=w.window(pid)
 if not h or w.owner(h)!=pid:return False
 if w.getfg()==h:return True
 # Only raise our own fullscreen game, undo temporary topmost on every exit.
 setpos=w.fn(w.U,'SetWindowPos',W.BOOL,W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)
 cloak=W.DWORD()
 test=w.fn(C.WinDLL('dwmapi'),'DwmGetWindowAttribute',C.c_long,W.HWND,W.DWORD,C.c_void_p,W.DWORD)
 if test(h,14,C.byref(cloak),4) or cloak.value:return False
 top=w.U.GetWindowLongW(h,-20)&8
 if top:return False
 try:
  if not setpos(h,-1,0,0,0,0,3):return False
  time.sleep(.5)
  if w.owner(h)!=pid:return False
  w.fg(h)
  if w.getfg()!=h:
   hit=w.fn(w.U,'WindowFromPoint',W.HWND,W.POINT)
   p=W.POINT(72,84)
   if not w.U.ClientToScreen(h,C.byref(p)) or hit(p)!=h:return False
   w.U.SetCursorPos(p.x,p.y)
   time.sleep(.25)
   q=W.POINT()
   if not w.U.GetCursorPos(C.byref(q)) or (q.x,q.y)!=(p.x,p.y) or hit(q)!=h or w.owner(h)!=pid:return False
   w.U.mouse_event(2,0,0,0,0);w.U.mouse_event(4,0,0,0,0)
   time.sleep(.4)
 finally:
  if w.owner(h)==pid:setpos(h,-2,0,0,0,0,3)
 return w.getfg()==h and w.owner(h)==pid
