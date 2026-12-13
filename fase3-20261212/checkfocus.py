import watch as w,focus,sys,ctypes as C,ctypes.wintypes as W
pid=int(sys.argv[1])
h=w.window(pid);g=w.getfg()
assert h and w.owner(h)==pid
def getr(x):
 buf=C.create_unicode_buffer(128);r=W.RECT();w.U.GetWindowRect(x,C.byref(r));w.U.GetClassNameW(x,buf,128)
 print(w.owner(x),buf.value,r.left,r.top,r.right,r.bottom)
 return r
r=getr(h);getr(g)
hit=w.fn(w.U,'WindowFromPoint',W.HWND,W.POINT)
for yy in [.1,.4,.6,.8]:
 print([w.owner(hit(W.POINT(int(r.left+(r.right-r.left)*xx),int(r.top+(r.bottom-r.top)*yy))))for xx in [.1,.3,.5,.7,.9]])
