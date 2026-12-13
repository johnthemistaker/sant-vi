from replay import *
import struct
need=set((w/'programs.txt').read_text().split())
with (w/'offline-plan/created-shaders.bin').open('rb')as f:
 assert f.read(8)==b'VICPSHD1'
 while n:=f.read(4):
  data=f.read(struct.unpack('<I',n)[0]);k=blake3(data).hexdigest()[:16]
  if k in need:
   (w/'profile-dxil'/(k+'.container')).write_bytes(data)
   need.remove(k)
 assert not need
