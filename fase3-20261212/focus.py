import watch as w,time,sys,ctypes as C,ctypes.wintypes as W
def focus(pid):
 h=w.window(pid)
 if not (h and w.owner(h)==pid):return False
 if w.getfg()==h:return True
 show=w.fn(w.U,'ShowWindowAsync',W.BOOL,W.HWND,C.c_int)
 if w.U.IsIconic(h):show(h,9);time.sleep(.5)
 if w.fg(h) and w.getfg()==h:return True
 fg=w.getfg()
 if not fg:return False
 src=w.K.GetCurrentThreadId();target=w.window_pid(fg,None)
 if src!=target and w.U.AttachThreadInput(src,target,True):
  try:
   if w.owner(h)==pid:w.fg(h)
  finally:w.U.AttachThreadInput(src,target,False)
 time.sleep(.25)
 return w.getfg()==h and w.owner(h)==pid
if __name__=='__main__':
 pid=int(sys.argv[1])
 print(focus(pid),w.owner(w.getfg()))
