"""Capture only the foreground client rectangle of the private process."""
import ctypes as C,ctypes.wintypes as W
from PIL import ImageGrab
from pathlib import Path
import watch as w
def snap(pid,path):
 h=w.window(pid)
 if not h or w.getfg()!=h or w.owner(h)!=pid:return False
 C.windll.user32.SetThreadDpiAwarenessContext(C.c_void_p(-4))
 r=W.RECT();p=W.POINT(0,0)
 if not w.U.GetClientRect(h,C.byref(r)) or not w.U.ClientToScreen(h,C.byref(p)):return False
 if r.right<320 or r.bottom<180:return False
 img=ImageGrab.grab(bbox=(p.x,p.y,p.x+r.right,p.y+r.bottom),all_screens=True)
 if w.getfg()!=h or w.owner(h)!=pid:return False
 img.thumbnail((960,540));img.save(path)
 if path.stem.startswith('rua'):
  import os
  img.thumbnail((448,252));dst=path.with_name('latest.jpg');tmp=path.with_name('latest.tmp.jpg');img.save(tmp);os.replace(tmp,dst);img.save(path.with_suffix('.jpg'))
 return True
if __name__=='__main__':
 import sys
 print(snap(int(sys.argv[1]),sys.argv[2]))



