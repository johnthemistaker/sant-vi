import ctypes as c, pathlib as pl
dll=c.WinDLL('nvapi64.dll')
query=dll.nvapi_QueryInterface
query.restype=c.c_void_p
query.argtypes=[c.c_uint]
H=c.c_void_p
def fn(i,*args):
 p=query(i)
 assert p
 return c.CFUNCTYPE(c.c_int,*args)(p)
def check(i):
 if i:raise RuntimeError(i)
def field(n):
 b=c.create_string_buffer(n)
 c.c_uint.from_buffer(b).value=n+65536
 return b
def report():
 check(fn(0x0150E828)())
 session=H()
 check(fn(0x0694D52E,H)(c.byref(session)))
 try:
  check(fn(0x375DBD6B,H)(session))
  h=H()
  check(fn(0x7E4A9A0B,H,c.c_wchar_p,H)(session,'larp',c.byref(h)))
  paths=list(pl.Path('C:/Sant-VI-dev/pso-20261211').glob('*.exe'))+list(pl.Path('S:/Sant-VI-dev/pso-20261211/target/release/deps').glob('larp_gpu-*.exe'))+list(pl.Path('C:/Users/joaop/Projetos/Sant-VI/forks/vodka-0.5.2/bin').glob('vodka.exe'))
  for path in paths:
   profile=H(); app=field(12296)
   rc=fn(0xEEE566B2,H,c.c_wchar_p,H,H)(session,str(path),c.byref(profile),app)
   if rc:
    print(path,rc);continue
   setting=field(12320)
   rc=fn(0x73BF8338,H,H,c.c_uint,H)(session,profile,0x001ABC0F,setting)
   print(path, 'in_larp=',profile.value==h.value,'app=',c.wstring_at(c.addressof(app)+8),'predef=',c.c_uint.from_buffer(app,4).value,'value=',hex(c.c_uint.from_buffer(setting,8220).value) if not rc else rc)
 finally:check(fn(0xDAD9CFF8,H)(session))
if __name__=='__main__':report()

